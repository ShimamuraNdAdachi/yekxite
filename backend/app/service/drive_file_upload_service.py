from datetime import datetime, timedelta, timezone

from fastapi import Request, status
from sqlmodel import Session

from app.constant.message.exceptions import CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE
from app.core.config import Config
from app.db.decorators import transactional
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType
from app.entity.persistent.upload_task import UploadTask
from app.enum.storage_scene import UploadScene
from app.enum.upload_task_status import UploadTaskStatus
from app.exception.errors import (
    BusinessException,
    FileNameInvalidException,
    FileSizeInvalidException,
    FileUploadSessionExpiredException,
)
from app.schema.response.upload_signature import UploadSignature
from app.service.common_service import GenericService
from app.service.drive_file_service import DriveFileService
from app.service.drive_file_share_service import DriveFileShareService
from app.service.file_service import FileService
from app.service.folder_service import FolderService
from app.service.storage.storage_service import StorageService
from app.service.upload_task_service import UploadTaskService
from app.core.logger import user_logger
from app.utils.callback import parse_callback_form
from app.utils.file import is_valid_filename
from app.utils.file_size import FileSize
from app.utils.storage.object_key import ObjectKeyBuilder

MAX_FILE_SIZE = Config.local_storage.chunk.default_max_file_size
DEFAULT_FILE_UPLOAD_SESSION_EXPIRY = Config.local_storage.upload.default_file_upload_session_expiry


class DriveFileUploadService(GenericService[DriveFile]):
    """云盘文件上传编排：注册任务 -> 直传签名 -> 回调落地"""

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=DriveFile)

    def register_upload_task(
            self,
            *,
            user_id: int,
            file_hash: str,
            file_size: int,
            file_name: str,
            file_info: str | None,
            parent_folder_id: int | None,
    ) -> tuple[UploadTask | None, UploadSignature | None]:
        if not is_valid_filename(file_name):
            raise FileNameInvalidException(file_name)

        size = FileSize(file_size, "B")
        if size <= 0 or size > FileSize(MAX_FILE_SIZE, "B"):
            raise FileSizeInvalidException(except_size=f"0-{MAX_FILE_SIZE}", actual_size=str(size))

        if parent_folder_id is not None:
            FolderService(self.session).validate_ownership(folder_id=parent_folder_id, user_id=user_id)

        # 秒传去重：相同内容已存在则直接绑定，跳过 OSS 上传
        exists_file = FileService(self.session).get_file_by_hash(file_hash)
        if exists_file is not None:
            user_logger.info(f"instant upload hit (dedup): user_id={user_id}, file_hash={file_hash}, file_name={file_name}")
            self.bind_existing_file(
                exists_file=exists_file,
                user_id=user_id,
                file_name=file_name,
                file_info=file_info,
                parent_folder_id=parent_folder_id,
            )
            return None, None

        object_key = ObjectKeyBuilder.build(user_id=user_id, scene=UploadScene.DRIVE_FILE)
        signature = StorageService.create_upload_signature(object_key)

        task = self.create_task(UploadTask.model_validate({
            "user_id": user_id,
            "scene": UploadScene.DRIVE_FILE,
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": file_name,
            "file_info": file_info,
            "parent_folder_id": parent_folder_id,
            "object_key": object_key,
            "status": UploadTaskStatus.PENDING,
            "created_at": datetime.now(timezone.utc),
            "expired_at": datetime.now(timezone.utc) + timedelta(seconds=DEFAULT_FILE_UPLOAD_SESSION_EXPIRY),
        }))

        user_logger.info(f"upload task registered: user_id={user_id}, file_name={file_name}, "
                         f"object_key={object_key}, size={file_size}")
        return task, signature

    @transactional()
    def create_task(self, task: UploadTask) -> UploadTask:
        return UploadTaskService(self.session).create_task(task)

    @transactional()
    def bind_existing_file(
            self,
            *,
            exists_file: FileEntity,
            user_id: int,
            file_name: str,
            file_info: str | None,
            parent_folder_id: int | None,
    ) -> DriveFile:
        file_entity = FileService(self.session).complete_upload(
            created_at=datetime.now(timezone.utc),
            original_name=file_name,
            storage_type=exists_file.storage_type,
            size=exists_file.size,
            uri=exists_file.uri,
            info=file_info,
            file_hash=exists_file.hash,
        )
        drive_file = DriveFileService(self.session).complete_upload(
            file_id=file_entity.id,
            created_at=datetime.now(timezone.utc),
            folder_id=parent_folder_id,
        )
        DriveFileShareService(self.session).create_owner_share(
            drive_file_id=drive_file.id,
            user_id=user_id,
        )
        return drive_file

    async def handle_callback(self, request: Request) -> None:
        await StorageService.verify_callback(request)

        params = parse_callback_form(await request.body(), required=("object", "size"))
        object_key = params["object"]
        try:
            size = int(params["size"])
        except ValueError:
            raise BusinessException(
                code=status.HTTP_400_BAD_REQUEST,
                message=CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE,
                detail=f"invalid callback size: {params['size']}",
            )

        user_logger.info(f"upload callback received: object_key={object_key}, size={size}")

        task = UploadTaskService(self.session).get_by_object_key(object_key)
        if task is None:
            raise FileUploadSessionExpiredException()
        if task.status != UploadTaskStatus.PENDING:
            # 重复回调或已处理，幂等返回
            return
        if task.file_size != size:
            raise FileSizeInvalidException(except_size=str(task.file_size), actual_size=str(size))
        self.finalize(task)

    @transactional()
    def finalize(self, task: UploadTask) -> DriveFile:
        file_entity = FileService(self.session).complete_upload(
            created_at=datetime.now(timezone.utc),
            original_name=task.file_name,
            storage_type=StorageType.OSS,
            size=task.file_size,
            uri=StorageService.build_uri(task.object_key),
            info=task.file_info,
            file_hash=task.file_hash,
        )
        drive_file = DriveFileService(self.session).complete_upload(
            file_id=file_entity.id,
            created_at=datetime.now(timezone.utc),
            folder_id=task.parent_folder_id,
        )
        DriveFileShareService(self.session).create_owner_share(
            drive_file_id=drive_file.id,
            user_id=task.user_id,
        )
        UploadTaskService(self.session).mark_completed(task.id)
        user_logger.info(f"upload finalized: user_id={task.user_id}, file_name={task.file_name}, file_id={drive_file.id}")
        return drive_file
