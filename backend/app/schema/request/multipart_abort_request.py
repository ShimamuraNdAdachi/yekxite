from pydantic import BaseModel, ConfigDict

from app.schema.encrypted_ID import SecretID


class MultipartAbortRequest(BaseModel):
    """中止加密分片上传并清理 OSS 已上传分片。"""

    upload_id: SecretID

    model_config = ConfigDict(from_attributes=True)
