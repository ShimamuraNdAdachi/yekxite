from sqlmodel import Session, select
from datetime import datetime, timezone
from collections.abc import Sequence

from app.service.common_service import SoftDeleteService
from app.entity.persistent.folder import Folder
from app.db.decorators import transactional
from app.utils.id import decode_id_or_raise
from app.utils.file import is_valid_dirname
from app.exception.errors import FolderNotBelongsToUserException
from app.constant.message.file import ROOT_FOLDER_NAME
from app.exception.errors import FolderNameInvalidException

DBFolderInstance = Folder | Sequence[Folder] | None


class FolderService(SoftDeleteService[Folder]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=Folder)

    def get_folder_path_name_list(self, folder_id: int) -> list[str]:
        path_list = []
        parent_id = folder_id
        while parent_id is not None:
            folder = self.session.exec(
                select(Folder).where(parent_id == Folder.id)
            ).first()
            path_list.append(folder.name)
            parent_id = folder.parent_id
        return path_list[::-1]

    def get_folder_path_id_list(self, folder_id: int) -> list[int]:
        path_list_rev = []
        parent_id = folder_id
        while parent_id is not None:
            folder = self.session.exec(
                select(Folder).where(parent_id == Folder.id)
            ).first()
            path_list_rev.append(folder.id)
            parent_id = folder.parent_id
        return path_list_rev[::-1]

    def get_folder_path_id_list_by_secret_id(self, folder_id: str) -> list[int | None]:
        if folder_id == ROOT_FOLDER_NAME:
            return []
        return self.get_folder_path_id_list(decode_id_or_raise(folder_id))

    def get_folder_path_breadcrumbs(self, folder_id: int) -> list[tuple]:
        items_rev = []
        parent_id = folder_id

        while parent_id is not None:
            folder = self.session.exec(
                select(Folder).where(parent_id == Folder.id)
            ).first()
            items_rev.append((folder.id, folder.name))
            parent_id = folder.parent_id
        return items_rev[::-1]

    def get_folder_path_breadcrumbs_by_secret_id(self, folder_id: str) -> list[tuple]:
        if folder_id == ROOT_FOLDER_NAME:
            return []
        return self.get_folder_path_breadcrumbs(decode_id_or_raise(folder_id))

    @transactional()
    def create_user_folder(self, user_id: int, folder_name: str, folder_parent_id: int) -> Folder:
        if not is_valid_dirname(folder_name):
            raise FolderNameInvalidException(folder_name)
        folder = self.create(Folder.model_validate({
            "user_id": user_id,
            "parent_id": folder_parent_id,
            "name": folder_name,
            "created_at": datetime.now(timezone.utc)
        }))
        return folder

    @transactional()
    def mark_user_folder_as_deleted(self, user_id: int, folder_id: str) -> bool:
        decoded_folder_id = decode_id_or_raise(folder_id)
        self.validate_ownership(user_id=user_id, folder_id=decoded_folder_id)
        return self.soft_delete(entity_id=decoded_folder_id)

    @transactional()
    def delete_user_folder(self, user_id: int, folder_id: str) -> bool:
        decoded_folder_id = decode_id_or_raise(folder_id)
        self.validate_ownership(user_id=user_id, folder_id=decoded_folder_id)
        return self.delete_by_id(decoded_folder_id)

    def get_all_child_folder(self, folder_id: int) -> Sequence[Folder]:
        statement = select(Folder).where(folder_id == Folder.parent_id)
        folders = self.session.exec(statement).all()
        return folders

    def get_child_folder(self, folder_id: int) -> Sequence[Folder]:
        statement = select(Folder).where((folder_id == Folder.parent_id) & (Folder.is_deleted == False))
        folders = self.session.exec(statement).all()
        return folders

    def get_user_root_folder(self, user_id: int) -> Sequence[Folder]:
        statement = select(Folder).where(
            (user_id == Folder.user_id) & (Folder.parent_id == None) & (Folder.is_deleted == False))
        folders = self.session.exec(statement).all()
        return folders

    def get_user_child_folder_by_secret_id(self, user_id: int, folder_id: str) -> Sequence[Folder]:
        if folder_id == ROOT_FOLDER_NAME:
            return self.get_user_root_folder(user_id=user_id)
        decoded_folder_id = decode_id_or_raise(folder_id)
        self.validate_ownership(folder_id=decoded_folder_id, user_id=user_id)
        return self.get_child_folder(decoded_folder_id)

    def check_folder_belongs_to_user(self, folder_id: int, user_id: int) -> bool:
        statement = select(Folder).where((folder_id == Folder.id) & (user_id == Folder.user_id))
        return self.session.exec(statement).first() is not None

    def validate_ownership(self, folder_id: int, user_id: int):
        if not self.check_folder_belongs_to_user(folder_id, user_id):
            raise FolderNotBelongsToUserException(user_id=user_id, folder_id=folder_id)

    def get_folder_by_id(self, folder_id: int) -> Folder:
        return self.session.exec(select(Folder).where((folder_id == Folder.id) & (Folder.is_deleted == False))).first()

    def get_user_folder_data_by_secret_id(self, folder_id: str, user_id: int):
        decoded_folder_id = decode_id_or_raise(folder_id)
        self.validate_ownership(folder_id=decoded_folder_id, user_id=user_id)
        return self.get_folder_by_id(decoded_folder_id)
