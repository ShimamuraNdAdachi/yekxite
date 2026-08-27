from sqlmodel import SQLModel, Field
from sqlalchemy.types import LargeBinary
from datetime import datetime
from enum import StrEnum


class StorageType(StrEnum):
    LOCAL = "local"
    DATABASE = "database"
    OSS = "oss"
    WEB = "web"
    WEBDAV = "webdav"


class FileEntity(SQLModel, table=True):
    __tablename__ = "file"
    id: int | None = Field(default=None, primary_key=True)
    info: str | None = Field(default=None)
    original_name: str
    storage_type: StorageType = Field(index=True)
    size: int | None
    uri: str | None = Field(index=True)
    hash: str | None
    created_at: datetime
    updated_at: datetime | None = Field(default=None)


class FileBlob(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    file_data: bytes = Field(sa_type=LargeBinary)  # BLOB 二进制
