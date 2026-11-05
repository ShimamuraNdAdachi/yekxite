from pydantic import BaseModel, ConfigDict

from app.schema.encrypted_ID import SecretID


class MultipartCompleteRequest(BaseModel):
    """完成加密分片上传。

    分片列表由服务端调用 OSS ListParts 权威获取，客户端不上报，避免伪造分片信息。
    """

    upload_id: SecretID

    model_config = ConfigDict(from_attributes=True)
