from pydantic import BaseModel, Field
from datetime import datetime
from typing import Literal

from app.schema.response.multipart_upload import MultipartUploadInfo


class UploadSignature(BaseModel):
    upload_url: str
    method: Literal["POST", "PUT"]
    object_key: str
    expire_at: datetime
    strategy: Literal["form", "put", "multipart"]
    headers: dict[str, str] = Field(default_factory=dict)
    form_data: dict[str, str] = Field(default_factory=dict)
    # strategy == "multipart" 时携带：加密分片上传参数
    multipart: MultipartUploadInfo | None = None
