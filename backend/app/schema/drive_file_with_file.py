from pydantic import BaseModel

from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.file import FileEntity


class DriveFileWithFile(BaseModel):
    drive: DriveFile
    file: FileEntity
