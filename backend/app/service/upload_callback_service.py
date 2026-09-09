from fastapi import Request
from sqlmodel import Session

from app.core.logger import app_logger
from app.service.file_upload_service import FileUploadService


class UploadCallbackService:
    """上传回调入口：统一交由 FileUploadService 处理，场景落地由 task.scene 决定。

    扩展新场景无需改此处，只需在 UploadScene 新增枚举值并注册对应场景处理器。
    """

    @classmethod
    async def handle(cls, request: Request, session: Session) -> None:
        app_logger.info("dispatch upload callback")
        await FileUploadService(session).handle_callback(request)
