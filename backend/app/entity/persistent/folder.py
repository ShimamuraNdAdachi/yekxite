from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime


class Folder(SQLModel, table=True):
    __tablename__ = "folder"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int
    parent_id: int | None = Field(default=None)
    name: str
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    is_deleted: bool = Field(default=False)
