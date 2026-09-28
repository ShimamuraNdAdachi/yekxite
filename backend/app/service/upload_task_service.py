from datetime import datetime, timezone

from sqlmodel import Session, select

from app.db.decorators import handle_db_error
from app.entity.persistent.upload_task import UploadTask
from app.enum.upload_task_status import UploadTaskStatus
from app.service.common_service import GenericService


class UploadTaskService(GenericService[UploadTask]):
    """上传任务状态机：pending -> completed / failed / expired"""

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=UploadTask)

    def create_task(self, task: UploadTask) -> UploadTask:
        return self.create(task)

    def get_by_object_key(self, object_key: str) -> UploadTask | None:
        statement = select(UploadTask).where(UploadTask.object_key == object_key)
        return self.session.exec(statement).first()

    def get_for_user(self, task_id: int, user_id: int) -> UploadTask | None:
        """按 id + 归属查询，避免越权操作他人的分片上传任务。"""
        statement = select(UploadTask).where(UploadTask.id == task_id, UploadTask.user_id == user_id)
        return self.session.exec(statement).first()

    def list_expired_pending_multipart(self) -> list[UploadTask]:
        """已过期且仍待完成的分片上传任务（用于清理 OSS 孤儿分片）。"""
        statement = select(UploadTask).where(UploadTask.status == UploadTaskStatus.PENDING)
        now = datetime.now(timezone.utc)
        expired_tasks: list[UploadTask] = []
        for task in self.session.exec(statement).all():
            if not (task.context or {}).get("multipart"):
                continue
            expired_at = task.expired_at
            # SQLite 读回的时间可能丢失时区信息，统一按 UTC 处理
            if expired_at is not None and expired_at.tzinfo is None:
                expired_at = expired_at.replace(tzinfo=timezone.utc)
            if expired_at is not None and expired_at < now:
                expired_tasks.append(task)
        return expired_tasks

    @handle_db_error()
    def mark_completed(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.COMPLETED

    @handle_db_error()
    def mark_failed(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.FAILED

    @handle_db_error()
    def mark_expired(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.EXPIRED
