import base64
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.entity.persistent.file_encryption import FileEncryption
from app.schema.response.encryption_metadata import EncryptionMetadata
from app.service.common_service import GenericService
from app.utils.encryption import unwrap_data_key, wrap_data_key


class FileEncryptionService(GenericService[FileEncryption]):
    """云盘文件加密元数据：DEK 包裹/解包、按 file 查询。"""

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=FileEncryption)

    def create_for_file(
            self,
            *,
            file_id: int,
            owner_user_id: int,
            algorithm: str,
            wrapping_scheme: str,
            key_version: int,
            raw_key: bytes,
            chunk_size: int,
            chunk_count: int,
            content_nonce: str,
            ciphertext_size: int,
    ) -> FileEncryption:
        """写入加密元数据。事务由调用方（finalize_encrypted）统一提交。"""
        return self.create(FileEncryption.model_validate({
            "file_id": file_id,
            "owner_user_id": owner_user_id,
            "algorithm": algorithm,
            "wrapping_scheme": wrapping_scheme,
            "key_version": key_version,
            "wrapped_key": wrap_data_key(raw_key),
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
        return unwrap_data_key(encryption.wrapped_key)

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
