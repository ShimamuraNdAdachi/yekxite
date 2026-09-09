from typing import Protocol

from sqlmodel import Session

from app.entity.persistent.file import FileEntity
from app.enum.storage_scene import UploadScene


class UploadSceneHandler(Protocol):
    """上传场景处理器：每个 UploadScene 实现「注册前授权」与「落地后处理」两步。

    通用上传流程（FileUploadService）负责 FileEntity / UploadTask / OSS / 秒传，
    场景差异由实现类注入。
    """

    def authorize_upload(self, *, session: Session, user_id: int, context: dict | None) -> None:
        """注册任务前的场景专属授权（如云盘校验父文件夹归属）。"""
        ...

    def finalize(self, *, session: Session, user_id: int, file_entity: FileEntity, context: dict | None) -> None:
        """文件落地 FileEntity 后的场景专属处理（如云盘建 DriveFile + owner 归属）。"""
        ...


_handlers: dict[UploadScene, UploadSceneHandler] = {}


def register_scene_handler(scene: UploadScene, handler: UploadSceneHandler) -> None:
    """注册场景处理器。各场景模块在导入时自行注册。"""
    _handlers[scene] = handler


def get_scene_handler(scene: UploadScene) -> UploadSceneHandler:
    handler = _handlers.get(scene)
    if handler is None:
        raise NotImplementedError(f"no upload scene handler registered for scene: {scene}")
    return handler
