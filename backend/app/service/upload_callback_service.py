from typing import Protocol
from urllib.parse import parse_qs

from fastapi import Request
from sqlmodel import Session

from app.enum.storage_scene import UploadScene
from app.service.drive_file_upload_service import DriveFileUploadService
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
        body = await request.body()
        params = parse_qs(body.decode("utf-8"))
        object_key = params["object"][0]
        _, scene_value, _ = ObjectKeyBuilder.parse(object_key)
        return UploadScene(scene_value)

    @classmethod
    async def handle(cls, request: Request, session: Session) -> None:
        scene = await cls.resolve_scene(request)
        handler_cls = cls.get_handler(scene)
        app_logger.info(f"dispatch upload callback: scene={scene}, handler={handler_cls.__name__}")
        await handler_cls(session).handle_callback(request)
