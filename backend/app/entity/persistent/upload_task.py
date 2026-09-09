from sqlalchemy import Column, DateTime, JSON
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
    context: dict | None = Field(default=None, sa_column=Column(JSON, nullable=True))  # 场景专属数据（云盘 parent_folder_id 等）
    object_key: str | None  # user/{uid}/{scene}/{task_id}
    status: UploadTaskStatus
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    expired_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
