from datetime import datetime, timezone

from sqlmodel import Session

from app.entity.persistent.file import FileEntity
from app.enum.storage_scene import UploadScene
from app.service.drive_file_service import DriveFileService
from app.service.drive_file_share_service import DriveFileShareService
from app.service.folder_service import FolderService
from app.service.upload.scene_handler import register_scene_handler


class DriveFileUploadSceneHandler:
    """云盘场景：注册前授权父文件夹归属，落地后建 DriveFile 与 owner 归属。"""

    def authorize_upload(self, *, session: Session, user_id: int, context: dict | None) -> None:
        parent_folder_id = (context or {}).get("parent_folder_id")
        if parent_folder_id is not None:
            FolderService(session).validate_ownership(folder_id=parent_folder_id, user_id=user_id)

    def finalize(self, *, session: Session, user_id: int, file_entity: FileEntity, context: dict | None) -> None:
        parent_folder_id = (context or {}).get("parent_folder_id")
        drive_file = DriveFileService(session).complete_upload(
            file_id=file_entity.id,
            created_at=datetime.now(timezone.utc),
            folder_id=parent_folder_id,
        )
        DriveFileShareService(session).create_owner_share(
            drive_file_id=drive_file.id,
            user_id=user_id,
        )


register_scene_handler(UploadScene.DRIVE_FILE, DriveFileUploadSceneHandler())
