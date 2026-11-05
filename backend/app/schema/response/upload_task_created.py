from pydantic import BaseModel

from app.schema.encrypted_ID import SecretIDOut
from app.schema.response.upload_signature import UploadSignature


class UploadTaskCreated(BaseModel):
    """上传任务创建结果：任务 id 对外只以加密字符串形式暴露。"""

    upload_id: SecretIDOut
    signature: UploadSignature
