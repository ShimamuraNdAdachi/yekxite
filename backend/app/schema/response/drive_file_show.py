from pydantic import BaseModel, ConfigDict
from datetime import datetime

from app.schema.encrypted_ID import SecretID
from app.schema.drive_file_with_file import DriveFileWithFile
from app.utils.id import encode_id


class DriveFileShow(BaseModel):
    id: SecretID
    file_name: str
    file_size: int
    file_info: str | None
    folder_id: SecretID | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_drive_file_with_file(cls, drive_resource: DriveFileWithFile):
        return cls(
            id=encode_id(drive_resource.drive.id),
            file_name=drive_resource.file.original_name,
            file_size=drive_resource.file.size,
            file_info=drive_resource.file.info,
            folder_id=encode_id(drive_resource.drive.folder_id) if drive_resource.drive.folder_id is not None else None,
            created_at=drive_resource.drive.created_at,
            updated_at=drive_resource.drive.updated_at
        )
