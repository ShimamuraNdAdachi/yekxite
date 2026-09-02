from sqlmodel import select, Session
from datetime import datetime

from app.service.common_service import GenericService
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType


class FileService(GenericService[FileEntity]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=FileEntity)

    def get_file_by_hash(self, file_hash: str) -> FileEntity:
        statement = select(FileEntity).where(FileEntity.hash == file_hash)
        return self.session.exec(statement).first()

    def get_file_by_id(self, file_id: int) -> FileEntity:
        return self.session.exec(select(FileEntity).where(FileEntity.id == file_id)).first()

    def complete_upload(
            self,
            created_at: datetime,
            original_name: str,
            storage_type: StorageType,
            size: int,
            uri: str,
            info: str | None,
            file_hash: str | None
    ):
        file = FileEntity.model_validate({
            "info": info,
            "original_name": original_name,
            "storage_type": storage_type,
            "size": size,
            "uri": uri,
            "hash": file_hash,
            "created_at": created_at
        })

        return self.create(file)
