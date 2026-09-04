from pydantic import BaseModel, ConfigDict
from datetime import datetime

from app.schema.encrypted_ID import SecretIDOut
from app.entity.persistent.folder import Folder


class FolderShow(BaseModel):
    id: SecretIDOut
    parent_id: SecretIDOut | None
    name: str
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_folder(cls, folder: Folder):
        return cls(
            id=folder.id,
            parent_id=folder.parent_id,
            name=folder.name,
            created_at=folder.created_at,
            updated_at=folder.updated_at
        )
