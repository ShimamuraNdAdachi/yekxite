from app.enum.storage_scene import UploadScene
from app.service.common_service import SessionService
from app.service.file_upload_service import FileUploadService


class DriveFileUploadService(SessionService):
    """云盘文件上传门面：固定 DRIVE_FILE 场景，转发到通用 FileUploadService。

    保留该类以维持云盘上传入口的独立性，内部仅做场景组装与转发，
    通用上传逻辑统一收敛到 FileUploadService。
    """

    def register_upload_task(
            self,
            *,
            user_id: int,
            file_hash: str,
            file_size: int,
            file_name: str,
            file_info: str | None,
            parent_folder_id: int | None,
            encrypted: bool = False,
    ):
        return FileUploadService(self.session).register_upload_task(
            user_id=user_id,
            file_hash=file_hash,
            file_size=file_size,
            file_name=file_name,
            file_info=file_info,
            scene=UploadScene.DRIVE_FILE,
            context={"parent_folder_id": parent_folder_id},
            encrypted=encrypted,
        )

    def complete_instant_upload(
            self,
            *,
            user_id: int,
            challenge_token: str,
            proof_hash: str,
    ):
        return FileUploadService(self.session).complete_instant_upload(
            user_id=user_id,
            challenge_token=challenge_token,
            proof_hash=proof_hash,
        )

    def issue_part_urls(self, *, user_id: int, task_id: int, part_numbers: list[int]):
        return FileUploadService(self.session).issue_part_urls(
            user_id=user_id,
            task_id=task_id,
            part_numbers=part_numbers,
        )

    def complete_multipart_upload(self, *, user_id: int, task_id: int):
        return FileUploadService(self.session).complete_multipart_upload(
            user_id=user_id,
            task_id=task_id,
        )

    def abort_multipart_upload(self, *, user_id: int, task_id: int):
        return FileUploadService(self.session).abort_multipart_upload(
            user_id=user_id,
            task_id=task_id,
        )
