from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class PartUrl(BaseModel):
    """单个分片的上传预签名地址。"""

    part_number: int
    url: str
    method: Literal["PUT"] = "PUT"
    headers: dict[str, str] = Field(default_factory=dict)
    expires_at: datetime


class MultipartUploadInfo(BaseModel):
    """加密分片上传所需的全部参数（随上传任务一次返回，分片 URL 分批签发）。"""

    algorithm: str
    key: str  # base64 编码的 DEK
    content_nonce: str  # hex，16 字符
    chunk_size: int
    chunk_count: int
    plaintext_size: int
    ciphertext_size: int
    # 每批申请的 part URL 数量
    part_url_batch_size: int
    # 首批 part_urls 覆盖 1..next_part_number-1，客户端从 next_part_number 继续按批申请
    next_part_number: int
    part_urls: list[PartUrl] = Field(default_factory=list)
