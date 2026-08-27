from pydantic import BaseModel, ConfigDict, Field

from app.schema.encrypted_ID import SecretID


class FolderCreate(BaseModel):
    folder_name: str
    parent_id: SecretID | None = Field(default=None)

    model_config = ConfigDict(from_attributes=True)
