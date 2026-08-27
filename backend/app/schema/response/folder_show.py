from pydantic import BaseModel, ConfigDict
from datetime import datetime

from app.schema.encrypted_ID import SecretID
from app.utils.id import encode_id
from app.entity.persistent.folder import Folder


class FolderShow(BaseModel):
    id: SecretID
    parent_id: SecretID | None
    name: str
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_folder(cls, folder: Folder):
        return cls(
            id=encode_id(folder.id),
            parent_id=encode_id(folder.parent_id) if folder.parent_id is not None else None,
            name=folder.name,
            created_at=folder.created_at,
            updated_at=folder.updated_at
        )
