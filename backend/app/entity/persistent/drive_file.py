from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime


class DriveFile(SQLModel, table=True):
    __tablename__ = "drive_file"
    id: int | None = Field(default=None, primary_key=True)
    file_id: int  # = Field(foreign_key="file.id")
    folder_id: int | None
    is_deleted: bool = Field(default=False)
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
