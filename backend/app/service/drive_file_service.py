from sqlmodel import Session, select
from datetime import datetime

from app.service.common_service import SoftDeleteService
from app.service.file_encryption_service import FileEncryptionService
from app.service.folder_service import FolderService
from app.service.drive_file_share_service import DriveFileShareService
from app.service.storage.storage_service import StorageService
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.file import FileEntity
from app.enum.drive_file_share_role import DriveFileShareRole
from app.enum.storage_type import StorageType
from app.db.decorators import transactional
from app.schema.drive_file_with_file import DriveFileWithFile
from app.schema.response.download_url import DownloadURL


class DriveFileService(SoftDeleteService[DriveFile]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=DriveFile)

    @transactional()
    def mark_user_file_as_deleted(self, user_id: int, file_id: int) -> bool:
        # 删除是写操作：仅 OWNER 可执行，EDITOR/VIEWER 只能读
        DriveFileShareService(self.session).validate_ownership(
            user_id=user_id,
            drive_file_id=file_id,
            required_roles=frozenset({DriveFileShareRole.OWNER}),
        )
        return self.soft_delete(entity_id=file_id)

    def get_drive_file_by_id(self, file_id: int) -> DriveFile | None:
        # 必须排除软删除记录：否则删除后仍能读取元数据并签发下载链接
        statement = select(DriveFile).where(
            (file_id == DriveFile.id) & (DriveFile.is_deleted == False)
        )
        return self.session.exec(statement).first()

    def get_user_drive_file_with_file_by_id(self, user_id: int, file_id: int) -> DriveFileWithFile | None:
        DriveFileShareService(self.session).validate_ownership(
            user_id=user_id,
            drive_file_id=file_id,
            required_roles=frozenset({DriveFileShareRole.OWNER, DriveFileShareRole.EDITOR, DriveFileShareRole.VIEWER})
        )
        drive_file = self.get_drive_file_by_id(file_id)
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
        """单次 join 取回目录下的全部 (DriveFile, FileEntity)。

        此前是对每个 drive_file 单独查一次 FileEntity（且在推导式的取值与 if 条件里
        各查一次，等于每行两次查询），200 个文件会产生约 400 次往返。
        """
        rows = self.session.exec(
            select(DriveFile, FileEntity)
            .join(FileEntity, FileEntity.id == DriveFile.file_id)
            .where(
                (DriveFile.folder_id == folder_id) & (DriveFile.is_deleted == False)
            )
        ).all()
        return [
            DriveFileWithFile.model_validate({"drive": drive_file, "file": file_entity})
            for drive_file, file_entity in rows
        ]

    def get_user_drive_file_with_file_by_folder(
            self,
            user_id: int,
            folder_id: int | None
    ) -> list[DriveFileWithFile]:
        if folder_id is None:
            return self.get_user_root_drive_file_with_file(user_id=user_id)
        FolderService(self.session).validate_ownership(user_id=user_id, folder_id=folder_id)
        return self.get_drive_file_with_file_by_folder_id(folder_id)

    def get_user_root_drive_file_with_file(self, user_id: int) -> list[DriveFileWithFile]:
        drive_file_shares = DriveFileShareService(self.session).get_user_file_shares(user_id)

        if not drive_file_shares:
            return []
        drive_file_ids = [drive_file_share.drive_file_id for drive_file_share in drive_file_shares]

        # 两条聚合查询替代"每个 share 各查一次又一次"（原实现是 O(shares) 次往返）
        drive_files = self.session.exec(
            select(DriveFile).where(
                DriveFile.id.in_(drive_file_ids),
                DriveFile.folder_id == None,  # noqa: E711 - SQLModel 需要 == None 生成 IS NULL
                DriveFile.is_deleted == False,
            )
        ).all()
        if not drive_files:
            return []

        file_ids = [drive_file.file_id for drive_file in drive_files]
        files_by_id = {
            file_entity.id: file_entity
            for file_entity in self.session.exec(
                select(FileEntity).where(FileEntity.id.in_(file_ids))
            ).all()
        }

        return [
            DriveFileWithFile.model_validate({"drive": drive_file, "file": files_by_id[drive_file.file_id]})
            for drive_file in drive_files
            if drive_file.file_id in files_by_id
        ]

    def get_user_file_download_url(self, user_id: int, file_id: int) -> DownloadURL | None:
        DriveFileShareService(self.session).validate_ownership(
            user_id=user_id,
            drive_file_id=file_id,
            required_roles=frozenset({DriveFileShareRole.OWNER, DriveFileShareRole.EDITOR, DriveFileShareRole.VIEWER})
        )
        drive_file = self.get_drive_file_by_id(file_id)
        if drive_file is None:
            return None
        file = self.session.exec(select(FileEntity).where(FileEntity.id == drive_file.file_id)).first()
        if file is None or file.uri is None or file.storage_type != StorageType.OSS:
            return None

        download_url = StorageService.get_download_url_for_uri(file.uri)
        # 加密文件附带解密参数：有读权限（owner/editor/viewer）即可取得 DEK，
        # 「可读 == 可解密」是服务端托管密钥模型的固有性质。
        encryption = FileEncryptionService(self.session).get_by_file_id(file.id)
        if encryption is not None:
            download_url.encryption = FileEncryptionService.build_metadata(encryption)
        return download_url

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
