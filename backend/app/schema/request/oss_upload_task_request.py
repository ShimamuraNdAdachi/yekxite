from pydantic import BaseModel, ConfigDict, Field

from app.schema.encrypted_ID import SecretID


class OssUploadTaskRequest(BaseModel):
    file_hash: str
    file_size: int
    file_name: str
    file_info: str | None = Field(default=None)
    parent_folder_id: SecretID | None = Field(default=None)

    model_config = ConfigDict(from_attributes=True)
