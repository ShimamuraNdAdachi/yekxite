from sqlmodel import Session, select
from datetime import datetime

from app.service.common_service import SoftDeleteService
from app.service.folder_service import FolderService
from app.service.drive_file_share_service import DriveFileShareService
from app.service.storage.storage_service import StorageService
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.file import FileEntity, StorageType
from app.constant.message.file import ROOT_FOLDER_NAME
from app.db.decorators import transactional
from app.utils.id import decode_id_or_raise
from app.schema.drive_file_with_file import DriveFileWithFile
from app.schema.response.download_url import DownloadURL


class DriveFileService(SoftDeleteService[DriveFile]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=DriveFile)

    @transactional()
    def mark_user_file_as_deleted(self, user_id: int, file_id: str) -> bool:
        decoded_drive_file_id = decode_id_or_raise(file_id)
        DriveFileShareService(self.session).validate_ownership(user_id=user_id, drive_file_id=decoded_drive_file_id)
        return self.soft_delete(entity_id=decoded_drive_file_id)

    def get_drive_file_by_id(self, file_id: int) -> DriveFile | None:
        statement = select(DriveFile).where(file_id == DriveFile.id)
        return self.session.exec(statement).first()

    def get_user_drive_file_with_file_by_secret_id(self, user_id: int, file_id: str) -> DriveFileWithFile | None:
        decoded_drive_file_id = decode_id_or_raise(file_id)
        DriveFileShareService(self.session).validate_ownership(user_id=user_id, drive_file_id=decoded_drive_file_id)
        drive_file = self.get_drive_file_by_id(decoded_drive_file_id)
        if drive_file is None:
            return None
        file = self.session.exec(select(FileEntity).where(FileEntity.id == drive_file.file_id)).first()
        if file is None:
            return None
        return DriveFileWithFile.model_validate({
            "drive": drive_file,
            "file": file
        })

    def get_drive_file_with_file_by_folder_id(self, folder_id: int) -> list[DriveFileWithFile]:
        # statement1 = select(DriveFile).where((DriveFile.folder_id == folder_id) & (DriveFile.is_deleted == False))
        # drive_files = self.session.exec(statement1).all()
        # drive_resources = []
        # for drive_file in drive_files:
        #     statement2 = select(FileEntity).where(FileEntity.id == drive_file.file_id)
        #     file = self.session.exec(statement2).first()
        #     if file is not None:
        #         drive_resources.append(DriveFileWithFile.model_validate({"drive": drive_file, "file": file}))
        # return drive_resources
        return [
            DriveFileWithFile.model_validate({
                "drive": drive_file,
                "file": self.session.exec(
                    select(FileEntity).where(FileEntity.id == drive_file.file_id)
                ).first()
            })
            for drive_file
            in self.session.exec(
                select(DriveFile).where(
                    (DriveFile.folder_id == folder_id) & (DriveFile.is_deleted == False)
                )
            ).all()
            if self.session.exec(
                select(FileEntity).where(FileEntity.id == drive_file.file_id)
            ).first() is not None
        ]

    def get_user_drive_file_with_file_by_folder_secret_id(
            self,
            user_id: int,
            folder_id: str
    ) -> list[DriveFileWithFile]:
        if folder_id == ROOT_FOLDER_NAME:
            return self.get_user_root_drive_file_with_file(user_id=user_id)
        decoded_folder_id = decode_id_or_raise(folder_id)
        FolderService(self.session).validate_ownership(user_id=user_id, folder_id=decoded_folder_id)
        return self.get_drive_file_with_file_by_folder_id(decoded_folder_id)

    def get_user_root_drive_file_with_file(self, user_id: int) -> list[DriveFileWithFile]:
        drive_file_shares = DriveFileShareService(self.session).get_user_file_shares(user_id)

        if not drive_file_shares:
            return []
        drive_file_ids = [drive_file_share.drive_file_id for drive_file_share in drive_file_shares]
        drive_resources = []
        for drive_file_id in drive_file_ids:
            statement1 = select(DriveFile).where(
                (DriveFile.id == drive_file_id) & (DriveFile.folder_id == None) & (DriveFile.is_deleted == False)
            )
            drive_file = self.session.exec(statement1).first()
            if drive_file is None:
                continue
            file = self.session.exec(select(FileEntity).where(FileEntity.id == drive_file.file_id)).first()
            if file is not None:
                drive_resources.append(
                    DriveFileWithFile.model_validate({
                        "drive": drive_file,
                        "file": file
                    })
                )
        return drive_resources

    def get_user_file_download_url(self, user_id: int, file_id: str) -> DownloadURL | None:
        decoded_drive_file_id = decode_id_or_raise(file_id)
        DriveFileShareService(self.session).validate_ownership(user_id=user_id, drive_file_id=decoded_drive_file_id)
        drive_file = self.get_drive_file_by_id(decoded_drive_file_id)
        if drive_file is None:
            return None
        file = self.session.exec(select(FileEntity).where(FileEntity.id == drive_file.file_id)).first()
        if file is None or file.uri is None or file.storage_type != StorageType.OSS:
            return None
        return StorageService.get_download_url_for_uri(file.uri)

    def complete_upload(
            self,
            file_id: int,
            created_at: datetime,
            folder_id: int | None
    ):
        drive_file = DriveFile.model_validate({
            "file_id": file_id,
            "folder_id": folder_id,
            "created_at": created_at
        })

        return self.create(drive_file)
