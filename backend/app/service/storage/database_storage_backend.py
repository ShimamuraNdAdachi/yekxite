from sqlmodel import Session

from app.entity.persistent.file import StorageType
from app.service.file_blob_service import FileBlobService
from app.service.storage.base import StorageBackend


class DatabaseStorageBackend(StorageBackend):
    """数据库 BLOB 存储：文件字节写入 FileBlob 表"""

    storage_type = StorageType.DATABASE

    def save(
            self,
            *,
            object_key: str,
            file_bytes: bytes | None = None,
            session: Session | None = None,
    ) -> str:
        if session is None:
            raise ValueError("DatabaseStorageBackend.save needs to explicitly pass session")
        if file_bytes is None:
            raise ValueError("DatabaseStorageBackend.save needs file_bytes")

        file_blob = FileBlobService(session).create_file_blob_from_file_bytes(file_bytes)
        return str(file_blob.id)
