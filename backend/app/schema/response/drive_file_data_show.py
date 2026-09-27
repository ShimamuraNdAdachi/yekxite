from pydantic import BaseModel, ConfigDict
from datetime import datetime

from app.schema.encrypted_ID import SecretIDOut
from app.schema.drive_file_with_file import DriveFileWithFile


class DriveFileDataShow(BaseModel):
    id: SecretIDOut
    file_name: str
    # 加密上传落地的文件 hash 为 NULL（加密标记见 file_encryption 表），列表项必须允许为空
    file_hash: str | None
    file_size: int
    file_info: str | None
    folder_id: SecretIDOut | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_drive_file_with_file(cls, drive_resource: DriveFileWithFile):
        drive = drive_resource.drive
        file = drive_resource.file
        return cls(
            id=drive.id,
            file_name=file.original_name,
            file_hash=file.hash,
            file_size=file.size,
            file_info=file.info,
            folder_id=drive.folder_id,
            created_at=drive.created_at,
            updated_at=drive.updated_at
        )
