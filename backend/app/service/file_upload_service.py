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
    FileUploadProofFailedException,
    FileUploadRateLimitException,
    FileUploadSessionExpiredException,
)
from app.repository.possession_proof_store import possession_proof_repository
from app.repository.rate_limiter import instant_upload_hash_limiter, instant_upload_user_limiter
from app.schema.response.possession_challenge import PossessionChallenge
from app.schema.response.upload_signature import UploadSignature
from app.service.common_service import GenericService
from app.service.file_service import FileService
from app.service.storage.storage_service import StorageService
from app.service.upload.scene_handler import get_scene_handler
from app.service.upload_task_service import UploadTaskService
from app.utils.callback import parse_callback_form
from app.utils.file import is_valid_filename
from app.utils.file_size import FileSize
from app.utils.storage.object_key import ObjectKeyBuilder

MAX_FILE_SIZE = Config.local_storage.chunk.default_max_file_size
DEFAULT_FILE_UPLOAD_SESSION_EXPIRY = Config.local_storage.upload.default_file_upload_session_expiry
INSTANT_UPLOAD_PROOF_BLOCK_SIZE = Config.local_storage.upload.instant_upload_proof_block_size
INSTANT_UPLOAD_PROOF_EXPIRY = Config.local_storage.upload.instant_upload_proof_expiry


class FileUploadService(GenericService[UploadTask]):
    """通用文件上传编排：注册任务 -> 直传签名 -> 回调落地。

    通用部分（FileEntity / UploadTask / OSS / 秒传）在此统一处理，
    场景差异（如云盘建 DriveFile + 归属）通过 UploadSceneHandler 注入。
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
    ) -> tuple[UploadTask | None, UploadSignature | None, PossessionChallenge | None]:
        if not is_valid_filename(file_name):
            raise FileNameInvalidException(file_name)

        size = FileSize(file_size, "B")
        if size <= 0 or size > FileSize(MAX_FILE_SIZE, "B"):
            raise FileSizeInvalidException(except_size=f"0-{MAX_FILE_SIZE}", actual_size=str(size))

        get_scene_handler(scene).authorize_upload(session=self.session, user_id=user_id, context=context)

        # 秒传去重：内容已存在时不再直接绑定，而是签发「持有证明」挑战，通过后才复用 OSS 对象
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
                return None, None, challenge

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
            file_hash=task.file_hash,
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
