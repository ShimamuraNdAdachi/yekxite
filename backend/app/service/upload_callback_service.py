from typing import Protocol

from fastapi import Request, status
from sqlmodel import Session

from app.constant.message.exceptions import CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE
from app.enum.storage_scene import UploadScene
from app.exception.errors import BusinessException
from app.service.drive_file_upload_service import DriveFileUploadService
from app.utils.callback import parse_callback_form
from app.utils.storage.object_key import ObjectKeyBuilder
from app.core.logger import app_logger


class UploadCallbackHandler(Protocol):
    """回调处理服务需实现的接口"""

    def __init__(self, session: Session) -> None: ...

    async def handle_callback(self, request: Request) -> None: ...


class UploadCallbackService:
    """上传回调分发器：按 object_key 中编码的 scene 选择对应服务处理回调。

    扩展新场景步骤：
    1. 在 UploadScene 中新增枚举值；
    2. 在 _handlers 中注册该场景对应的服务类（实现 UploadCallbackHandler）。
    """

    _handlers: dict[UploadScene, type[UploadCallbackHandler]] = {
        UploadScene.DRIVE_FILE: DriveFileUploadService,
    }

    @classmethod
    def get_handler(cls, scene: UploadScene) -> type[UploadCallbackHandler]:
        handler_cls = cls._handlers.get(scene)
        if handler_cls is None:
            raise NotImplementedError(f"no callback handler registered for scene: {scene}")
        return handler_cls

    @classmethod
    async def resolve_scene(cls, request: Request) -> UploadScene:
        params = parse_callback_form(await request.body(), required=("object",))
        object_key = params["object"]
        try:
            _, scene_value, _ = ObjectKeyBuilder.parse(object_key)
            return UploadScene(scene_value)
        except ValueError:
            raise BusinessException(
                code=status.HTTP_400_BAD_REQUEST,
                message=CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE,
                detail=f"invalid callback object key: {object_key}",
            )

    @classmethod
    async def handle(cls, request: Request, session: Session) -> None:
        scene = await cls.resolve_scene(request)
        handler_cls = cls.get_handler(scene)
        app_logger.info(f"dispatch upload callback: scene={scene}, handler={handler_cls.__name__}")
        await handler_cls(session).handle_callback(request)
