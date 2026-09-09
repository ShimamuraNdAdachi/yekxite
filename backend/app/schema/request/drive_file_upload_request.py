from pydantic import ConfigDict, Field

from app.schema.encrypted_ID import SecretID
from app.schema.request.upload_task_request import UploadTaskRequest


class DriveFileUploadRequest(UploadTaskRequest):
    """云盘文件上传请求：在通用字段基础上追加目标父文件夹。"""

    parent_folder_id: SecretID | None = Field(default=None)

    model_config = ConfigDict(from_attributes=True)
