from sqlmodel import Session

from app.service.common_service import GenericService
from app.entity.persistent.file_blob import FileBlob
from app.db.decorators import handle_db_error


class FileBlobService(GenericService[FileBlob]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=FileBlob)

    @handle_db_error()
    def create_file_blob(self, file_blob: FileBlob):
        return self.create(obj_in=file_blob)

    @handle_db_error()
    def create_file_blob_from_file_bytes(self, file_bytes: bytes):
        return self.create_file_blob(FileBlob.model_validate({"file_data": file_bytes}))
