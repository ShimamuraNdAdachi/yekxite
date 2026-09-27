from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from sqlmodel import Session

from app.enum.storage_type import StorageType
from app.schema.response.download_url import DownloadURL
from app.schema.response.multipart_upload import PartUrl
from app.schema.response.upload_signature import UploadSignature

if TYPE_CHECKING:
    from fastapi import Request


class StorageBackend(ABC):
    """存储后端抽象：OSS / 数据库 / WEBDAV 都实现该接口"""

    storage_type: StorageType

    @abstractmethod
    def save(
            self,
            *,
            object_key: str,
            file_bytes: bytes | None = None,
            session: Session | None = None,
    ) -> str:
        """持久化字节到该后端，返回存储 uri"""
        ...


class DirectUploadBackend(StorageBackend):
    """支持客户端直传对象存储的后端（如 OSS）"""

    @abstractmethod
    def create_upload_signature(self, object_key: str) -> UploadSignature:
        """生成直传签名（客户端凭签名直传对象存储）"""
        ...

    @abstractmethod
    def build_uri(self, object_key: str) -> str:
        """由 object_key 构造存储 uri"""
        ...

    def build_host(self) -> str:
        """对象存储访问域名（分片上传返回对象基地址用）"""
        raise NotImplementedError("build_host not supported by this backend")

    @abstractmethod
    async def verify_callback(self, request: "Request") -> None:
        """校验对象存储的回调请求合法性"""
        ...

    @abstractmethod
    def delete_object(self, object_key: str) -> None:
        ...

    @abstractmethod
    def object_exists(self, object_key: str) -> bool:
        ...

    @abstractmethod
    def get_download_url(self, object_key: str, source: str | None = None) -> DownloadURL:
        ...

    @abstractmethod
    def read_object_range(
            self,
            object_key: str,
            source: str | None,
            offset: int,
            length: int,
    ) -> bytes:
        """读取对象指定字节区间（秒传持有证明抽样校验用）"""
        ...

    # 分片上传（加密上传用）：默认不支持，由具体后端覆盖。
    # 不用 @abstractmethod，避免影响不提供分片能力的后端。
    def initiate_multipart_upload(self, object_key: str) -> str:
        raise NotImplementedError("multipart upload not supported by this backend")

    def presign_upload_part(
            self,
            object_key: str,
            upload_id: str,
            part_numbers: list[int],
    ) -> list[PartUrl]:
        raise NotImplementedError("multipart upload not supported by this backend")

    def list_parts(
            self,
            object_key: str,
            upload_id: str,
    ) -> list[tuple[int, str, int]]:
        """返回已上传分片的 (part_number, etag, size)，size 为服务端权威值。"""
        raise NotImplementedError("multipart upload not supported by this backend")

    def complete_multipart_upload(
            self,
            object_key: str,
            upload_id: str,
            parts: list[tuple[int, str]],
    ) -> None:
        raise NotImplementedError("multipart upload not supported by this backend")

    def abort_multipart_upload(self, object_key: str, upload_id: str) -> None:
        raise NotImplementedError("multipart upload not supported by this backend")
