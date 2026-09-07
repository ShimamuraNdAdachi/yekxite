from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime
from app.enum.storage_type import StorageType


class FileEntity(SQLModel, table=True):
    __tablename__ = "file"
    id: int | None = Field(default=None, primary_key=True)
    info: str | None = Field(default=None)
    original_name: str
    storage_type: StorageType = Field(index=True)
    size: int | None
    uri: str | None = Field(index=True)
    hash: str | None
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
