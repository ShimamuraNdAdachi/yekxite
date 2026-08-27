from sqlmodel import Session, select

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

    def mark_completed(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.COMPLETED

    def mark_failed(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.FAILED

    def mark_expired(self, task_id: int) -> None:
        task = self.get_by_id(task_id)
        if task is not None:
            task.status = UploadTaskStatus.EXPIRED
