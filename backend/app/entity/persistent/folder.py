from sqlmodel import SQLModel, Field
from datetime import datetime


class Folder(SQLModel, table=True):
    __tablename__ = "folder"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int
    parent_id: int | None = Field(default=None)
    name: str
    created_at: datetime
    updated_at: datetime | None = Field(default=None)
    is_deleted: bool = Field(default=False)
