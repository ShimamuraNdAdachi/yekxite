from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime

from app.enum.storage_scene import UploadScene
from app.enum.upload_task_status import UploadTaskStatus


class UploadTask(SQLModel, table=True):
    __tablename__ = "upload_task"
    id: int | None = Field(default=None, primary_key=True)
    user_id: int
    scene: UploadScene
    file_hash: str  # 秒传去重 + 回调校验
    file_size: int
    file_name: str
    file_info: str | None
    parent_folder_id: int | None  # 云盘场景才有
    object_key: str | None  # user/{uid}/{scene}/{task_id}
    status: UploadTaskStatus
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    expired_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
