import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Request, status
from sqlmodel import Session

from app.constant.message.exceptions import CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE
from app.core.config import Config
from app.core.logger import security_logger, user_logger
from app.db.decorators import transactional
from app.entity.non_persistent.possession_proof import PossessionProof
from app.entity.persistent.file import FileEntity
from app.entity.persistent.upload_task import UploadTask
from app.enum.storage_scene import UploadScene
from app.enum.storage_type import StorageType
from app.enum.upload_task_status import UploadTaskStatus
from app.exception.errors import (
    BusinessException,
    FileNameInvalidException,
    FileSizeInvalidException,
    FileUploadException,
    FileUploadNotCompleteException,
    FileUploadProofFailedException,
    FileUploadRateLimitException,
    FileUploadSessionExpiredException,
    FileUploadSessionNotBelongsToUserException,
)
from app.repository.possession_proof_store import possession_proof_repository
from app.repository.rate_limiter import instant_upload_hash_limiter, instant_upload_user_limiter
from app.schema.response.multipart_upload import MultipartUploadInfo, PartUrl
from app.schema.response.possession_challenge import PossessionChallenge
from app.schema.response.upload_signature import UploadSignature
from app.service.common_service import GenericService
from app.service.file_encryption_service import FileEncryptionService
from app.service.file_service import FileService
from app.service.storage.storage_service import StorageService
from app.service.upload.scene_handler import get_scene_handler
from app.service.upload_task_service import UploadTaskService
from app.utils.callback import parse_callback_form
from app.utils.encryption import (
    MASTER_KEY_WRAPPING_SCHEME,
    current_master_key_version,
    wrap_data_key,
)
from app.utils.file import is_valid_filename
from app.utils.file_size import FileSize
from app.utils.storage.object_key import ObjectKeyBuilder

MAX_FILE_SIZE = Config.upload.chunk.default_max_file_size
DEFAULT_FILE_UPLOAD_SESSION_EXPIRY = Config.upload.default_file_upload_session_expiry
INSTANT_UPLOAD_PROOF_BLOCK_SIZE = Config.upload.instant_upload_proof_block_size
INSTANT_UPLOAD_PROOF_EXPIRY = Config.upload.instant_upload_proof_expiry

# 加密分片上传参数（前后端必须逐字节一致，见常量定义处注释）
# 分块大小/批次/密钥版本在调用处读 Config，避免 import 期固化导致配置校验被绕过
ENCRYPTION_ALGORITHM = Config.encryption.algorithm
ENCRYPTION_WRAPPING_SCHEME = MASTER_KEY_WRAPPING_SCHEME
DEK_BYTES = 32
CONTENT_NONCE_BYTES = 8
GCM_TAG_BYTES = 16


class FileUploadService(GenericService[UploadTask]):
    """通用文件上传编排：注册任务 -> 直传签名 -> 回调落地。

    通用部分（FileEntity / UploadTask / OSS / 秒传）在此统一处理，
    场景差异（如云盘建 DriveFile + 归属）通过 UploadSceneHandler 注入。

    加密上传（encrypted=True）走分片路径：客户端分块 AES-GCM 加密后凭预签名 URL
    直传 OSS，再调用 complete 接口由后端校验分片并落地。密钥由服务端托管
    （DEK 由后端生成并用 E2EE_MASTER_KEY 包裹），后端可解密，非零知识 E2EE。
    """

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=UploadTask)

    def register_upload_task(
            self,
            *,
            user_id: int,
            file_hash: str,
            file_size: int,
            file_name: str,
            file_info: str | None,
            scene: UploadScene,
            context: dict | None,
            encrypted: bool = False,
    ) -> tuple[UploadTask | None, UploadSignature | None, PossessionChallenge | None]:
        if not is_valid_filename(file_name):
            raise FileNameInvalidException(file_name)

        size = FileSize(file_size, "B")
        if size <= 0 or size > FileSize(MAX_FILE_SIZE, "B"):
            raise FileSizeInvalidException(except_size=f"0-{MAX_FILE_SIZE}", actual_size=str(size))

        if encrypted and not Config.encryption.enabled:
            raise FileUploadException(detail="encrypted upload is disabled by configuration")

        get_scene_handler(scene).authorize_upload(session=self.session, user_id=user_id, context=context)

        # 秒传去重：内容已存在时不再直接绑定，而是签发「持有证明」挑战，通过后才复用 OSS 对象。
        # 优先级：总开关 instant_upload_enabled 关闭时一律跳过去重；开启时明文上传参与去重，
        # 加密上传再由 dedup_enabled_for_encrypted 决定。
        dedup_enabled = Config.is_instant_upload_enabled(encrypted=encrypted)
        if dedup_enabled and encrypted:
            # 加密文件不存明文 hash，能命中的只可能是明文对象；直接复用会让请求加密的
            # 客户端拿到明文（静默加密降级）。预留开关开启时也回退为正常加密上传。
            security_logger.warning(
                f"encrypted instant upload is not supported; falling back to encrypted upload: "
                f"user_id={user_id}, file_hash={file_hash}"
            )
            dedup_enabled = False

        if dedup_enabled:
            challenge = self._issue_challenge_or_none(
                user_id=user_id,
                file_hash=file_hash,
                file_size=file_size,
                file_name=file_name,
                file_info=file_info,
                scene=scene,
                context=context,
            )
            if challenge is not None:
                return None, None, challenge

        if encrypted:
            return self._register_encrypted_upload_task(
                user_id=user_id,
                file_hash=file_hash,
                file_size=file_size,
                file_name=file_name,
                file_info=file_info,
                scene=scene,
                context=context,
            )

        object_key = ObjectKeyBuilder.build(user_id=user_id, scene=scene)
        signature = StorageService.create_upload_signature(object_key)

        task = self.create_task(UploadTask.model_validate({
            "user_id": user_id,
            "scene": scene,
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": file_name,
            "file_info": file_info,
            "context": context,
            "object_key": object_key,
            "status": UploadTaskStatus.PENDING,
            "created_at": datetime.now(timezone.utc),
            "expired_at": datetime.now(timezone.utc) + timedelta(seconds=DEFAULT_FILE_UPLOAD_SESSION_EXPIRY),
        }))

        user_logger.info(f"upload task registered: user_id={user_id}, file_name={file_name}, "
                         f"object_key={object_key}, size={file_size}")
        return task, signature, None

    def _issue_challenge_or_none(
            self,
            *,
            user_id: int,
            file_hash: str,
            file_size: int,
            file_name: str,
            file_info: str | None,
            scene: UploadScene,
            context: dict | None,
    ) -> PossessionChallenge | None:
        """秒传去重命中则返回持有证明挑战；未命中返回 None（调用方回退普通上传）。

        空哈希不做内容寻址：加密上传会显式传空串，历史数据也可能存在 ``hash=''``，
        若放行会让空串成为可命中的“公共哈希”。
        """
        if not file_hash:
            return None

        exists_file = FileService(self.session).get_file_by_hash(file_hash)
        if exists_file is not None:
            # 严格 size 匹配：哈希与大小必须同时命中才走秒传，否则视为探测，回退普通上传（不回显是否存在）
            if exists_file.size != file_size or exists_file.storage_type != StorageType.OSS or exists_file.uri is None:
                security_logger.warning(
                    f"instant upload dedup mismatch: user_id={user_id}, file_hash={file_hash}, "
                    f"claimed_size={file_size}, actual_size={exists_file.size}, storage_type={exists_file.storage_type}"
                )
            else:
                if not instant_upload_user_limiter.allow(f"user:{user_id}"):
                    security_logger.warning(f"instant upload rate limited (user): user_id={user_id}, file_hash={file_hash}")
                    raise FileUploadRateLimitException()
                if not instant_upload_hash_limiter.allow(f"hash:{file_hash}"):
                    security_logger.warning(f"instant upload rate limited (hash): user_id={user_id}, file_hash={file_hash}")
                    raise FileUploadRateLimitException()

                user_logger.info(f"instant upload hit (dedup): user_id={user_id}, file_hash={file_hash}, file_name={file_name}")
                challenge = self._issue_possession_challenge(
                    exists_file=exists_file,
                    user_id=user_id,
                    file_name=file_name,
                    file_info=file_info,
                    scene=scene,
                    context=context,
                )
                return challenge

        return None

    def _register_encrypted_upload_task(
            self,
            *,
            user_id: int,
            file_hash: str,
            file_size: int,
            file_name: str,
            file_info: str | None,
            scene: UploadScene,
            context: dict | None,
    ) -> tuple[UploadTask, UploadSignature, None]:
        """创建加密分片上传任务：发起 OSS 分片上传、生成 DEK 并返回首批分片签名。"""
        chunk_size = Config.encryption.default_chunk_size
        max_chunks = Config.upload.chunk.default_max_chunks
        batch_size_limit = Config.encryption.default_part_url_batch_size
        chunk_count = (file_size + chunk_size - 1) // chunk_size
        if chunk_count <= 0 or chunk_count > max_chunks:
            raise FileSizeInvalidException(
                except_size=f"1-{max_chunks} chunks",
                actual_size=str(chunk_count),
            )
        ciphertext_size = file_size + GCM_TAG_BYTES * chunk_count

        raw_key = secrets.token_bytes(DEK_BYTES)
        content_nonce = secrets.token_bytes(CONTENT_NONCE_BYTES).hex()
        object_key = ObjectKeyBuilder.build(user_id=user_id, scene=scene)
        oss_upload_id = StorageService.initiate_multipart_upload(object_key)

        # 以创建任务时的写入版本包裹；若任务完成前发生轮换，finalize 会用记录版本解包、
        # 再按当前写入版本重新包裹（旧 key 在任务完成前必须保留在 keyring 中）。
        key_version = current_master_key_version()
        task_context = dict(context or {})
        task_context["encryption"] = {
            "algorithm": ENCRYPTION_ALGORITHM,
            "wrapping_scheme": ENCRYPTION_WRAPPING_SCHEME,
            "key_version": key_version,
            # DEK 在任务完成前暂存于任务上下文，完成时转存到 file_encryption 表
            "wrapped_key": wrap_data_key(raw_key, key_version),
            "chunk_size": chunk_size,
            "chunk_count": chunk_count,
            "content_nonce": content_nonce,
            "ciphertext_size": ciphertext_size,
        }
        task_context["multipart"] = {"oss_upload_id": oss_upload_id}

        task = self.create_task(UploadTask.model_validate({
            "user_id": user_id,
            "scene": scene,
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": file_name,
            "file_info": file_info,
            "context": task_context,
            "object_key": object_key,
            "status": UploadTaskStatus.PENDING,
            "created_at": datetime.now(timezone.utc),
            "expired_at": datetime.now(timezone.utc) + timedelta(seconds=DEFAULT_FILE_UPLOAD_SESSION_EXPIRY),
        }))

        batch_size = min(batch_size_limit, chunk_count)
        part_urls = StorageService.presign_upload_part(
            object_key, oss_upload_id, list(range(1, batch_size + 1))
        )

        signature = UploadSignature(
            upload_url=StorageService.build_host(),
            method="PUT",
            object_key=object_key,
            expire_at=task.expired_at,
            strategy="multipart",
            multipart=MultipartUploadInfo(
                algorithm=ENCRYPTION_ALGORITHM,
                key=base64.b64encode(raw_key).decode("ascii"),
                content_nonce=content_nonce,
                chunk_size=chunk_size,
                chunk_count=chunk_count,
                plaintext_size=file_size,
                ciphertext_size=ciphertext_size,
                part_url_batch_size=batch_size_limit,
                next_part_number=batch_size + 1,
                part_urls=part_urls,
            ),
        )

        user_logger.info(f"encrypted upload task registered: user_id={user_id}, file_name={file_name}, "
                         f"object_key={object_key}, size={file_size}, chunks={chunk_count}")
        return task, signature, None

    @transactional()
    def create_task(self, task: UploadTask) -> UploadTask:
        return UploadTaskService(self.session).create_task(task)

    @transactional()
    def bind_existing_file(
            self,
            *,
            exists_file: FileEntity,
            user_id: int,
            file_name: str,
            file_info: str | None,
            scene: UploadScene,
            context: dict | None,
    ) -> FileEntity:
        file_entity = FileService(self.session).complete_upload(
            created_at=datetime.now(timezone.utc),
            original_name=file_name,
            storage_type=exists_file.storage_type,
            size=exists_file.size,
            uri=exists_file.uri,
            info=file_info,
            file_hash=exists_file.hash,
        )
        get_scene_handler(scene).finalize(
            session=self.session,
            user_id=user_id,
            file_entity=file_entity,
            context=context,
        )
        return file_entity

    def _issue_possession_challenge(
            self,
            *,
            exists_file: FileEntity,
            user_id: int,
            file_name: str,
            file_info: str | None,
            scene: UploadScene,
            context: dict | None,
    ) -> PossessionChallenge:
        """为秒传命中签发持有证明挑战：随机抽一个字节区间，服务端读 OSS 该区间并预计算期望哈希。"""
        size = exists_file.size
        length = min(INSTANT_UPLOAD_PROOF_BLOCK_SIZE, size)
        offset = secrets.randbelow(size - length + 1)
        range_bytes = StorageService.read_object_range_for_uri(exists_file.uri, offset, length)

        challenge_token = secrets.token_hex(32)
        expected_hash = hashlib.sha256(challenge_token.encode("utf-8") + range_bytes).hexdigest()

        expires_at = datetime.now(timezone.utc) + timedelta(seconds=INSTANT_UPLOAD_PROOF_EXPIRY)
        possession_proof_repository.save(challenge_token, PossessionProof(
            user_id=user_id,
            file_hash=exists_file.hash,
            file_name=file_name,
            file_info=file_info,
            scene=scene,
            context=context,
            expected_hash=expected_hash,
            expires_at=expires_at,
        ))

        return PossessionChallenge(
            challenge_token=challenge_token,
            offset=offset,
            length=length,
            algorithm="sha256",
            expires_at=expires_at,
        )

    def complete_instant_upload(
            self,
            *,
            user_id: int,
            challenge_token: str,
            proof_hash: str,
    ) -> FileEntity:
        """校验秒传持有证明，通过后复用已有 OSS 对象完成绑定。"""
        # 防御性校验：总开关关闭后，即使存在历史挑战也不得再完成秒传绑定
        if not Config.upload.instant_upload_enabled:
            security_logger.warning(
                f"instant upload proof rejected (disabled by config): user_id={user_id}"
            )
            raise FileUploadException(detail="instant upload is disabled by configuration")

        proof = possession_proof_repository.get(challenge_token)
        if proof is None or proof.is_expired() or proof.user_id != user_id:
            security_logger.warning(
                f"instant upload proof invalid token: user_id={user_id}, challenge_token={challenge_token}"
            )
            raise FileUploadProofFailedException(user_id=user_id)

        # 单次有效：无论后续成败都立即作废，防重放
        possession_proof_repository.delete(challenge_token)

        if not secrets.compare_digest(proof.expected_hash, proof_hash):
            security_logger.warning(
                f"instant upload proof mismatch: user_id={user_id}, file_hash={proof.file_hash}"
            )
            raise FileUploadProofFailedException(user_id=user_id)

        exists_file = FileService(self.session).get_file_by_hash(proof.file_hash)
        if exists_file is None:
            raise FileUploadProofFailedException(user_id=user_id)

        user_logger.info(f"instant upload verified: user_id={user_id}, file_hash={proof.file_hash}, file_name={proof.file_name}")
        return self.bind_existing_file(
            exists_file=exists_file,
            user_id=user_id,
            file_name=proof.file_name,
            file_info=proof.file_info,
            scene=proof.scene,
            context=proof.context,
        )

    # ------------------------------------------------------------------
    # 加密分片上传：分批签发分片 URL -> 完成后校验分片并落地
    # ------------------------------------------------------------------

    def issue_part_urls(self, *, user_id: int, task_id: int, part_numbers: list[int]) -> list[PartUrl]:
        """按批签发分片上传预签名地址（最多 max_part_url_batch_size 个/次）。"""
        max_batch = Config.encryption.max_part_url_batch_size
        if not part_numbers or len(part_numbers) > max_batch:
            raise FileUploadException(detail=f"part_numbers size must be within 1-{max_batch}")

        task = self._get_pending_multipart_task(user_id=user_id, task_id=task_id)
        chunk_count = self._multipart_context(task)["encryption"]["chunk_count"]
        for part_number in part_numbers:
            if part_number < 1 or part_number > chunk_count:
                raise FileUploadException(detail=f"part_number {part_number} out of range 1-{chunk_count}")

        return StorageService.presign_upload_part(
            task.object_key,
            self._multipart_context(task)["multipart"]["oss_upload_id"],
            part_numbers,
        )

    def complete_multipart_upload(self, *, user_id: int, task_id: int) -> FileEntity | None:
        """校验所有分片（以 OSS ListParts 为准）后完成分片上传并落地。

        返回 None 表示任务此前已完成（幂等重试）。
        """
        task = UploadTaskService(self.session).get_for_user(task_id, user_id)
        if task is None or not (task.context or {}).get("multipart"):
            security_logger.warning(
                f"multipart complete on invalid task: user_id={user_id}, task_id={task_id}"
            )
            raise FileUploadSessionNotBelongsToUserException(user_id=user_id, session_id=str(task_id))

        if task.status == UploadTaskStatus.COMPLETED:
            return None
        if task.status != UploadTaskStatus.PENDING or self._is_expired(task):
            raise FileUploadSessionExpiredException()

        context = self._multipart_context(task)
        encryption = context["encryption"]
        oss_upload_id = context["multipart"]["oss_upload_id"]

        uploaded_parts = StorageService.list_parts(task.object_key, oss_upload_id)
        self._verify_parts(
            uploaded_parts,
            file_size=task.file_size,
            chunk_size=encryption["chunk_size"],
            chunk_count=encryption["chunk_count"],
        )

        # 以 OSS 返回的 etag 为准完成分片合并，客户端上报的 etag 不参与决策
        StorageService.complete_multipart_upload(
            task.object_key,
            oss_upload_id,
            [(part_number, etag) for part_number, etag, _ in sorted(uploaded_parts)],
        )
        return self.finalize_encrypted(task)

    def abort_multipart_upload(self, *, user_id: int, task_id: int) -> None:
        """中止分片上传并清理 OSS 已上传分片（非 PENDING 任务幂等返回）。"""
        task = UploadTaskService(self.session).get_for_user(task_id, user_id)
        if task is None or not (task.context or {}).get("multipart"):
            security_logger.warning(
                f"multipart abort on invalid task: user_id={user_id}, task_id={task_id}"
            )
            raise FileUploadSessionNotBelongsToUserException(user_id=user_id, session_id=str(task_id))

        if task.status != UploadTaskStatus.PENDING:
            return

        StorageService.abort_multipart_upload(
            task.object_key, self._multipart_context(task)["multipart"]["oss_upload_id"]
        )
        self.mark_task_failed(task.id)

    @staticmethod
    def _multipart_context(task: UploadTask) -> dict:
        context = task.context or {}
        if not context.get("multipart") or not context.get("encryption"):
            raise FileUploadSessionExpiredException()
        return context

    def _get_pending_multipart_task(self, *, user_id: int, task_id: int) -> UploadTask:
        task = UploadTaskService(self.session).get_for_user(task_id, user_id)
        if task is None or not (task.context or {}).get("multipart"):
            security_logger.warning(
                f"multipart task access denied: user_id={user_id}, task_id={task_id}"
            )
            raise FileUploadSessionNotBelongsToUserException(user_id=user_id, session_id=str(task_id))
        if task.status != UploadTaskStatus.PENDING or self._is_expired(task):
            raise FileUploadSessionExpiredException()
        return task

    @staticmethod
    def _is_expired(task: UploadTask) -> bool:
        expired_at = task.expired_at
        if expired_at is None:
            return False
        if expired_at.tzinfo is None:
            expired_at = expired_at.replace(tzinfo=timezone.utc)
        return expired_at < datetime.now(timezone.utc)

    @staticmethod
    def _verify_parts(
            uploaded_parts: list[tuple[int, str, int]],
            *,
            file_size: int,
            chunk_size: int,
            chunk_count: int,
    ) -> None:
        """以 OSS 权威分片大小校验完整性：分片号必须恰好覆盖 1..chunk_count，且长度符合加密布局。"""
        actual_sizes = {part_number: size for part_number, _, size in uploaded_parts}
        expected_numbers = set(range(1, chunk_count + 1))
        if set(actual_sizes) != expected_numbers:
            raise FileUploadNotCompleteException(
                detail=f"uploaded parts {sorted(actual_sizes)} do not match expected 1..{chunk_count}"
            )

        last_plain_len = file_size - (chunk_count - 1) * chunk_size
        for part_number, size in actual_sizes.items():
            plain_len = chunk_size if part_number < chunk_count else last_plain_len
            expected_size = plain_len + GCM_TAG_BYTES
            if size != expected_size:
                raise FileSizeInvalidException(
                    except_size=str(expected_size),
                    actual_size=str(size),
                    detail=f"part_number={part_number}",
                )

    @transactional()
    def mark_task_failed(self, task_id: int) -> None:
        UploadTaskService(self.session).mark_failed(task_id)

    @transactional()
    def mark_task_expired(self, task_id: int) -> None:
        UploadTaskService(self.session).mark_expired(task_id)

    async def handle_callback(self, request: Request) -> None:
        await StorageService.verify_callback(request)

        params = parse_callback_form(await request.body(), required=("object", "size"))
        object_key = params["object"]
        try:
            size = int(params["size"])
        except ValueError:
            raise BusinessException(
                code=status.HTTP_400_BAD_REQUEST,
                message=CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE,
                detail=f"invalid callback size: {params['size']}",
            )

        user_logger.info(f"upload callback received: object_key={object_key}, size={size}")

        task = UploadTaskService(self.session).get_by_object_key(object_key)
        if task is None:
            raise FileUploadSessionExpiredException()
        if (task.context or {}).get("encryption") is not None:
            # 加密任务通过分片上传，OSS 表单回调不会触发；只能由 /upload/multipart/complete 落地
            security_logger.warning(
                f"form callback ignored for encrypted task: object_key={object_key}, task_id={task.id}"
            )
            return
        if task.status != UploadTaskStatus.PENDING:
            # 重复回调或已处理，幂等返回
            return
        if task.file_size != size:
            raise FileSizeInvalidException(except_size=str(task.file_size), actual_size=str(size))
        self.finalize(task)

    @transactional()
    def finalize(self, task: UploadTask) -> FileEntity:
        file_entity = FileService(self.session).complete_upload(
            created_at=datetime.now(timezone.utc),
            original_name=task.file_name,
            storage_type=StorageType.OSS,
            size=task.file_size,
            uri=StorageService.build_uri(task.object_key),
            info=task.file_info,
            # 秒传总开关关闭时客户端不再计算哈希（传空串），落库归一为 NULL，
            # 避免空字符串成为可命中的“哈希”
            file_hash=task.file_hash or None,
        )
        get_scene_handler(task.scene).finalize(
            session=self.session,
            user_id=task.user_id,
            file_entity=file_entity,
            context=task.context,
        )
        UploadTaskService(self.session).mark_completed(task.id)
        user_logger.info(f"upload finalized: user_id={task.user_id}, file_name={task.file_name}, file_id={file_entity.id}")
        return file_entity

    @transactional()
    def finalize_encrypted(self, task: UploadTask) -> FileEntity:
        """加密分片上传落地：FileEntity.hash 置空 + 写入加密元数据 + 场景归属。"""
        context = self._multipart_context(task)
        encryption = context["encryption"]

        # hash 置空：结构上让加密文件永远无法命中秒传去重（无论去重代码是否被调用）
        file_entity = FileService(self.session).complete_upload(
            created_at=datetime.now(timezone.utc),
            original_name=task.file_name,
            storage_type=StorageType.OSS,
            size=task.file_size,
            uri=StorageService.build_uri(task.object_key),
            info=task.file_info,
            file_hash=None,
        )
        # 任务创建时记录的版本用于解包；create_for_file 再按当前写入版本重新包裹，
        # 因此「任务创建后轮换主密钥」也能正确落地，不会写出版本与密文不匹配的记录。
        raw_key = FileEncryptionService.unwrap_raw(
            wrapped_key=encryption["wrapped_key"],
            key_version=encryption["key_version"],
            wrapping_scheme=encryption["wrapping_scheme"],
            extra={"task_id": task.id},
        )
        FileEncryptionService(self.session).create_for_file(
            file_id=file_entity.id,
            owner_user_id=task.user_id,
            algorithm=encryption["algorithm"],
            wrapping_scheme=encryption["wrapping_scheme"],
            raw_key=raw_key,
            chunk_size=encryption["chunk_size"],
            chunk_count=encryption["chunk_count"],
            content_nonce=encryption["content_nonce"],
            ciphertext_size=encryption["ciphertext_size"],
        )
        get_scene_handler(task.scene).finalize(
            session=self.session,
            user_id=task.user_id,
            file_entity=file_entity,
            context=task.context,
        )
        UploadTaskService(self.session).mark_completed(task.id)
        user_logger.info(f"encrypted upload finalized: user_id={task.user_id}, file_name={task.file_name}, "
                         f"file_id={file_entity.id}, chunks={encryption['chunk_count']}")
        return file_entity
