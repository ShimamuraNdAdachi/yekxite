from pydantic import BaseModel, ConfigDict
from datetime import datetime

from app.schema.encrypted_ID import SecretID
from app.schema.drive_file_with_file import DriveFileWithFile
from app.utils.id import encode_id


class DriveFileDataShow(BaseModel):
    id: SecretID
    file_name: str
    file_hash: str
    file_size: int
    file_info: str | None
    folder_id: SecretID | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_drive_file_with_file(cls, drive_resource: DriveFileWithFile):
        drive = drive_resource.drive
        file = drive_resource.file
        return cls(
            id=encode_id(drive.id),
            file_name=file.original_name,
            file_hash=file.hash,
            file_size=file.size,
            file_info=file.info,
            folder_id=encode_id(drive.folder_id) if drive.folder_id is not None else None,
            created_at=drive.created_at,
            updated_at=drive.updated_at
        )
