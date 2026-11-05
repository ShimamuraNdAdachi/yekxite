import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from cryptography.fernet import InvalidToken
from sqlmodel import Session, func, select

from app.entity.persistent.file_encryption import FileEncryption
from app.exception.errors import EncryptionKeyUnavailableException
from app.schema.response.encryption_metadata import EncryptionMetadata
from app.service.common_service import GenericService
from app.utils.encryption import (
    SUPPORTED_WRAPPING_SCHEMES,
    UnknownMasterKeyVersionError,
    current_master_key_version,
    unwrap_data_key,
    wrap_data_key,
)

# rewrap 报告中保留的错误明细上限：避免大量坏数据把 CLI 输出/内存撑爆
MAX_REWAP_ERRORS = 50


@dataclass
class RewrapResult:
    """一次性 rewrap 的统计结果（供脚本输出与测试断言）。"""

    target_version: int
    source_version: int | None
    dry_run: bool
    scanned: int = 0
    rewrapped: int = 0
    verified: int = 0
    skipped: int = 0
    failed: int = 0
    batches: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    errors_truncated: int = 0


class FileEncryptionService(GenericService[FileEncryption]):
    """云盘文件加密元数据：DEK 包裹/解包、按 file 查询、主密钥版本迁移。"""

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=FileEncryption)

    def create_for_file(
            self,
            *,
            file_id: int,
            owner_user_id: int,
            algorithm: str,
            wrapping_scheme: str,
            raw_key: bytes,
            chunk_size: int,
            chunk_count: int,
            content_nonce: str,
            ciphertext_size: int,
    ) -> FileEncryption:
        """写入加密元数据。事务由调用方（finalize_encrypted）统一提交。

        DEK 始终用**当前写入版本**（``Config.encryption.master_key_version``）包裹：
        即使任务创建后发生过主密钥轮换，落地时也会转存为新版本。
        """
        if wrapping_scheme not in SUPPORTED_WRAPPING_SCHEMES:
            raise EncryptionKeyUnavailableException(
                reason="unsupported_wrapping_scheme",
                key_version=None,
                wrapping_scheme=wrapping_scheme,
                file_id=file_id,
            )

        key_version = current_master_key_version()
        return self.create(FileEncryption.model_validate({
            "file_id": file_id,
            "owner_user_id": owner_user_id,
            "algorithm": algorithm,
            "wrapping_scheme": wrapping_scheme,
            "key_version": key_version,
            "wrapped_key": wrap_data_key(raw_key, key_version),
            "chunk_size": chunk_size,
            "chunk_count": chunk_count,
            "content_nonce": content_nonce,
            "ciphertext_size": ciphertext_size,
            "created_at": datetime.now(timezone.utc),
        }))

    def get_by_file_id(self, file_id: int) -> FileEncryption | None:
        statement = select(FileEncryption).where(FileEncryption.file_id == file_id)
        return self.session.exec(statement).first()

    @staticmethod
    def unwrap(encryption: FileEncryption) -> bytes:
        """按记录中的 wrapping_scheme / key_version 解包 DEK。"""
        return FileEncryptionService.unwrap_raw(
            wrapped_key=encryption.wrapped_key,
            key_version=encryption.key_version,
            wrapping_scheme=encryption.wrapping_scheme,
            file_id=encryption.file_id,
        )

    @staticmethod
    def unwrap_raw(
            *,
            wrapped_key: str,
            key_version: int,
            wrapping_scheme: str,
            file_id: int | None = None,
            extra: dict[str, Any] | None = None,
    ) -> bytes:
        """按版本解包 DEK，并把密钥侧失败统一映射为可诊断的领域异常。

        - 未知 wrapping_scheme：未来版本数据被旧代码读取，或记录被篡改；
        - 未知 key_version：keyring 缺少该版本（轮换时提前移除旧 key 的典型症状）；
        - InvalidToken / 非 ASCII：版本存在但密钥不匹配，或 wrapped_key 损坏。
        """
        if wrapping_scheme not in SUPPORTED_WRAPPING_SCHEMES:
            raise EncryptionKeyUnavailableException(
                reason="unsupported_wrapping_scheme",
                key_version=key_version,
                wrapping_scheme=wrapping_scheme,
                file_id=file_id,
                extra=extra,
            )
        try:
            return unwrap_data_key(wrapped_key, key_version)
        except UnknownMasterKeyVersionError as exc:
            raise EncryptionKeyUnavailableException(
                reason="unknown_key_version",
                key_version=key_version,
                wrapping_scheme=wrapping_scheme,
                file_id=file_id,
                extra=extra,
            ) from exc
        except (InvalidToken, UnicodeEncodeError) as exc:
            raise EncryptionKeyUnavailableException(
                reason="invalid_token",
                key_version=key_version,
                wrapping_scheme=wrapping_scheme,
                file_id=file_id,
                extra=extra,
            ) from exc

    @classmethod
    def build_metadata(cls, encryption: FileEncryption) -> EncryptionMetadata:
        """解包 DEK 并组装下载解密参数。"""
        return EncryptionMetadata(
            algorithm=encryption.algorithm,
            key=base64.b64encode(cls.unwrap(encryption)).decode("ascii"),
            content_nonce=encryption.content_nonce,
            chunk_size=encryption.chunk_size,
            chunk_count=encryption.chunk_count,
            plaintext_size=encryption.ciphertext_size - 16 * encryption.chunk_count,
            ciphertext_size=encryption.ciphertext_size,
        )

    # ------------------------------------------------------------------
    # 主密钥轮换：把历史版本的 wrapped DEK 重新包裹到当前写入版本
    # ------------------------------------------------------------------

    def count_by_key_version(self) -> dict[int, int]:
        """按 key_version 统计记录数（轮换前核对分布、轮换后验证清零）。"""
        statement = (
            select(FileEncryption.key_version, func.count())
            .group_by(FileEncryption.key_version)
            .order_by(FileEncryption.key_version)
        )
        return {version: count for version, count in self.session.exec(statement).all()}

    def rewrap_stale_keys(
            self,
            *,
            batch_size: int = 500,
            dry_run: bool = False,
            source_version: int | None = None,
            limit: int | None = None,
    ) -> RewrapResult:
        """把 ``key_version != 当前版本`` 的记录重包裹为当前版本。

        - 按主键 keyset 分批（``id > cursor``），每批独立提交；中断后再次运行即可续跑，
          因为已处理的记录不再满足 ``key_version != target``；
        - ``dry_run`` 只做解包校验并统计，不写库；
        - ``source_version`` 可只迁移指定旧版本；
        - ``limit`` 限制本次扫描的记录数（灰度/熔断用），不限制时直到扫完。
        - 单条记录失败（缺 key / 坏 token / 未知 scheme）只计数并继续，不中断整批；
          失败记录保持原样，下次运行会再次尝试。
        """
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if limit is not None and limit < 1:
            raise ValueError("limit must be >= 1")

        target_version = current_master_key_version()
        result = RewrapResult(
            target_version=target_version,
            source_version=source_version,
            dry_run=dry_run,
        )

        cursor = 0
        remaining = limit
        while True:
            page_size = batch_size if remaining is None else min(batch_size, remaining)
            if page_size <= 0:
                break

            statement = (
                select(FileEncryption)
                .where(FileEncryption.key_version != target_version)
                .where(FileEncryption.id > cursor)
            )
            if source_version is not None:
                statement = statement.where(FileEncryption.key_version == source_version)
            statement = statement.order_by(FileEncryption.id).limit(page_size)

            rows = self.session.exec(statement).all()
            if not rows:
                break

            result.batches += 1
            for row in rows:
                cursor = row.id
                result.scanned += 1
                self._rewrap_one(
                    row,
                    target_version=target_version,
                    dry_run=dry_run,
                    result=result,
                )

            if not dry_run:
                # 每批独立提交：进程崩溃只丢失当前批，已提交批次不会重复处理
                self.session.commit()

            if remaining is not None:
                remaining -= len(rows)
                if remaining <= 0:
                    break
            if len(rows) < page_size:
                break

        return result

    def _rewrap_one(
            self,
            encryption: FileEncryption,
            *,
            target_version: int,
            dry_run: bool,
            result: RewrapResult,
    ) -> None:
        if encryption.wrapping_scheme not in SUPPORTED_WRAPPING_SCHEMES:
            result.skipped += 1
            self._record_rewrap_error(result, encryption, reason="unsupported_wrapping_scheme")
            return

        try:
            raw_key = unwrap_data_key(encryption.wrapped_key, encryption.key_version)
        except UnknownMasterKeyVersionError:
            result.failed += 1
            self._record_rewrap_error(result, encryption, reason="unknown_key_version")
            return
        except (InvalidToken, UnicodeEncodeError):
            result.failed += 1
            self._record_rewrap_error(result, encryption, reason="invalid_token")
            return

        if dry_run:
            result.verified += 1
            return

        encryption.wrapped_key = wrap_data_key(raw_key, target_version)
        encryption.key_version = target_version
        self.session.add(encryption)
        result.rewrapped += 1

    @staticmethod
    def _record_rewrap_error(
            result: RewrapResult,
            encryption: FileEncryption,
            *,
            reason: str,
    ) -> None:
        if len(result.errors) >= MAX_REWAP_ERRORS:
            result.errors_truncated += 1
            return
        result.errors.append({
            "encryption_id": encryption.id,
            "file_id": encryption.file_id,
            "key_version": encryption.key_version,
            "wrapping_scheme": encryption.wrapping_scheme,
            "reason": reason,
        })
