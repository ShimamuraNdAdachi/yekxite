from pydantic import BaseModel, ConfigDict, Field

from app.schema.encrypted_ID import SecretID


class DriveFileUploadBasicData(BaseModel):
    file_hash: str
    file_size: int
    file_name: str
    file_info: str | None = Field(default=None)
    chunks_hash: list[str]
    parent_folder_id: SecretID | None

    model_config = ConfigDict(from_attributes=True)


DriveFileUploadBasicData.model_rebuild()
