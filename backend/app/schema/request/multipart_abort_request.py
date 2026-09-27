from pydantic import BaseModel, ConfigDict


class MultipartAbortRequest(BaseModel):
    """中止加密分片上传并清理 OSS 已上传分片。"""

    upload_id: int

    model_config = ConfigDict(from_attributes=True)
