from pydantic import BaseModel


class OSSUploadPolicy(BaseModel):
    policy: str
    x_oss_signature_version: str
    x_oss_credential: str
    x_oss_date: str
    signature: str
    host: str
    dir: str
    security_token: str
    callback: str
    key: str
