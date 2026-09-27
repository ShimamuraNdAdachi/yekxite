from pydantic import BaseModel
from typing import Literal
from datetime import datetime

from app.schema.response.encryption_metadata import EncryptionMetadata


class DownloadURL(BaseModel):
    url: str
    method: Literal["GET"]
    expires_at: datetime
    # 加密文件携带：客户端据此分块解密；明文文件为 None
    encryption: EncryptionMetadata | None = None
