from sqlmodel import Session

from app.enum.storage_type import StorageType
from app.schema.response.download_url import DownloadURL
from app.schema.response.multipart_upload import PartUrl
from app.schema.response.upload_signature import UploadSignature
from app.service.storage.base import StorageBackend
from app.service.storage.database_storage_backend import DatabaseStorageBackend
from app.service.storage.oss.oss_service import OssService
from app.utils.storage.uri import parse_storage_uri


class StorageService:
    """存储 facade：按 StorageType 分发到具体 backend"""

    _backends: dict[StorageType, StorageBackend] = {
        StorageType.OSS: OssService(),
        StorageType.DATABASE: DatabaseStorageBackend(),
    }

    @classmethod
    def get_backend(cls, storage_type: StorageType) -> StorageBackend:
        backend = cls._backends.get(storage_type)
        if backend is None:
            raise NotImplementedError(f"storage backend not implemented: {storage_type}")
        return backend

    @classmethod
    def save(
            cls,
            storage_type: StorageType,
            *,
            object_key: str,
            file_bytes: bytes | None = None,
            session: Session | None = None,
    ) -> str:
        return cls.get_backend(storage_type).save(
            object_key=object_key,
            file_bytes=file_bytes,
            session=session,
        )

    @classmethod
    def create_upload_signature(cls, object_key: str) -> UploadSignature:
        return cls.get_backend(StorageType.OSS).create_upload_signature(object_key)

    @classmethod
    def build_uri(cls, object_key: str) -> str:
        return cls.get_backend(StorageType.OSS).build_uri(object_key)

    @classmethod
    def build_host(cls) -> str:
        return cls.get_backend(StorageType.OSS).build_host()

    @classmethod
    async def verify_callback(cls, request) -> None:
        await cls.get_backend(StorageType.OSS).verify_callback(request)

    @classmethod
    def delete_object(cls, object_key: str) -> None:
        cls.get_backend(StorageType.OSS).delete_object(object_key)

    @classmethod
    def object_exists(cls, object_key: str) -> bool:
        return cls.get_backend(StorageType.OSS).object_exists(object_key)

    @classmethod
    def get_download_url(cls, object_key: str, source: str | None = None) -> DownloadURL:
        download_obj = cls.get_backend(StorageType.OSS).get_download_url(object_key, source=source)
        return DownloadURL.model_validate({
            'url': download_obj.url,
            'method': download_obj.method,
            'expires_at': download_obj.expiration
        })

    @classmethod
    def get_download_url_for_uri(cls, uri: str) -> DownloadURL:
        """根据存储 uri（OSS 格式为 {bucket}/{object_key}）生成下载链接，bucket 以数据库 uri 为准"""
        source, object_key = parse_storage_uri(uri)
        return cls.get_download_url(object_key, source=source)

    @classmethod
    def read_object_range_for_uri(cls, uri: str, offset: int, length: int) -> bytes:
        """根据存储 uri 读取指定字节区间（秒传持有证明抽样校验用）"""
        source, object_key = parse_storage_uri(uri)
        return cls.get_backend(StorageType.OSS).read_object_range(
            object_key=object_key,
            source=source,
            offset=offset,
            length=length,
        )

    # ---------------------- 分片上传（加密上传用） ----------------------

    @classmethod
    def initiate_multipart_upload(cls, object_key: str) -> str:
        return cls.get_backend(StorageType.OSS).initiate_multipart_upload(object_key)

    @classmethod
    def presign_upload_part(
            cls,
            object_key: str,
            upload_id: str,
            part_numbers: list[int],
    ) -> list[PartUrl]:
        return cls.get_backend(StorageType.OSS).presign_upload_part(object_key, upload_id, part_numbers)

    @classmethod
    def list_parts(cls, object_key: str, upload_id: str) -> list[tuple[int, str, int]]:
        return cls.get_backend(StorageType.OSS).list_parts(object_key, upload_id)

    @classmethod
    def complete_multipart_upload(
            cls,
            object_key: str,
            upload_id: str,
            parts: list[tuple[int, str]],
    ) -> None:
        cls.get_backend(StorageType.OSS).complete_multipart_upload(object_key, upload_id, parts)

    @classmethod
    def abort_multipart_upload(cls, object_key: str, upload_id: str) -> None:
        cls.get_backend(StorageType.OSS).abort_multipart_upload(object_key, upload_id)
