from app.core.logger import app_logger
from app.db.session import get_db
from app.repository.token_store import token_repository
from app.service.file_upload_service import FileUploadService
from app.service.storage.storage_service import StorageService
from app.service.upload_task_service import UploadTaskService


async def clean_up_expired_tokens_tasks():
    removed = token_repository.clean_expires()
    if removed:
        app_logger.info(f"cleaned up {removed} expired token(s)")


async def clean_up_stale_multipart_uploads_tasks():
    """中止超时未完成的分片上传，避免 OSS 上残留孤儿分片持续计费。

    单个任务失败不影响其余任务（记录 warning 后继续）；OSS abort 失败的任务
    保留 PENDING 状态，留给下一轮清理重试，否则孤儿分片永远不会被回收。
    """
    gen = get_db()
    session = next(gen)
    try:
        tasks = UploadTaskService(session).list_expired_pending_multipart()
        for task in tasks:
            oss_upload_id = (task.context or {}).get("multipart", {}).get("oss_upload_id")
            try:
                # 先在 OSS 侧清理：成功后才把任务标记为 expired
                if oss_upload_id and task.object_key:
                    StorageService.abort_multipart_upload(task.object_key, oss_upload_id)
                FileUploadService(session).mark_task_expired(task.id)
                app_logger.info(f"cleaned up stale multipart upload: task_id={task.id}")
            except Exception as e:  # noqa: BLE001 - 清理任务不应因单条失败而中断整轮
                app_logger.warning(
                    f"failed to clean up stale multipart upload (will retry next round): "
                    f"task_id={task.id}, error={e}"
                )
    finally:
        gen.close()
