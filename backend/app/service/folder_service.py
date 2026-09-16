from sqlmodel import Session, select
from datetime import datetime, timezone
from collections.abc import Sequence
from fastapi import status

from app.service.common_service import SoftDeleteService
from app.entity.persistent.folder import Folder
from app.db.decorators import transactional
from app.utils.file import is_valid_dirname
from app.core.logger import security_logger
from app.constant.value.folder import MAX_FOLDER_DEPTH
from app.constant.message.exceptions import FOLDER_ANCESTRY_INVALID_EXCEPTION_MESSAGE
from app.exception.errors import FolderNotBelongsToUserException, FolderNameInvalidException, BusinessException



class FolderService(SoftDeleteService[Folder]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=Folder)

    def get_folder_path_breadcrumbs(self, *, user_id: int, folder_id: int | None) -> list[tuple]:
        """自顶向下返回 (folder_id, name) 面包屑。

        必须校验归属，否则任意登录用户可借 folder_id 枚举他人文件夹名。
        同时保护三类脏数据：不存在的祖先（None）、已软删除的祖先、parent_id 成环。
        """
        if folder_id is None:
            return []

        self.validate_ownership(user_id=user_id, folder_id=folder_id)

        items_rev: list[tuple] = []
        seen: set[int] = set()
        parent_id: int | None = folder_id

        while parent_id is not None:
            if parent_id in seen or len(items_rev) >= MAX_FOLDER_DEPTH:
                security_logger.warning(
                    f"folder ancestry aborted: user_id={user_id}, folder_id={folder_id}, "
                    f"visited={len(items_rev)}, current={parent_id}"
                )
                raise BusinessException(code=status.HTTP_409_CONFLICT, message=FOLDER_ANCESTRY_INVALID_EXCEPTION_MESSAGE)
            seen.add(parent_id)

            folder = self.get_folder_by_id(parent_id)
            if folder is None:
                break

            self.validate_ownership(user_id=user_id, folder_id=folder.id)
            items_rev.append((folder.id, folder.name))
            parent_id = folder.parent_id

        return items_rev[::-1]

    @transactional()
    def create_user_folder(self, user_id: int, folder_name: str, folder_parent_id: int | None) -> Folder:
        if not is_valid_dirname(folder_name):
            raise FolderNameInvalidException(folder_name)
        if folder_parent_id is not None:
            self.validate_ownership(folder_id=folder_parent_id, user_id=user_id)
        folder = self.create(Folder.model_validate({
            "user_id": user_id,
            "parent_id": folder_parent_id,
            "name": folder_name,
            "created_at": datetime.now(timezone.utc)
        }))
        return folder

    @transactional()
    def mark_user_folder_as_deleted(self, user_id: int, folder_id: int) -> bool:
        self.validate_ownership(user_id=user_id, folder_id=folder_id)
        return self.soft_delete(entity_id=folder_id)

    def get_subfolders(self, folder_id: int) -> Sequence[Folder]:
        statement = select(Folder).where((folder_id == Folder.parent_id) & (Folder.is_deleted == False))
        folders = self.session.exec(statement).all()
        return folders

    def get_user_root_folders(self, user_id: int) -> Sequence[Folder]:
        statement = select(Folder).where(
            (user_id == Folder.user_id) & (Folder.parent_id == None) & (Folder.is_deleted == False))
        folders = self.session.exec(statement).all()
        return folders

    def get_user_subfolders(self, user_id: int, folder_id: int | None) -> Sequence[Folder]:
        if folder_id is None:
            return self.get_user_root_folders(user_id=user_id)
        self.validate_ownership(folder_id=folder_id, user_id=user_id)
        return self.get_subfolders(folder_id)

    def check_folder_belongs_to_user(self, folder_id: int, user_id: int) -> bool:
        statement = select(Folder).where(
            (folder_id == Folder.id)
            & (user_id == Folder.user_id)
            & (Folder.is_deleted == False)
        )
        return self.session.exec(statement).first() is not None

    def validate_ownership(self, user_id: int, folder_id: int):
        if not self.check_folder_belongs_to_user(folder_id=folder_id, user_id=user_id):
            raise FolderNotBelongsToUserException(user_id=user_id, folder_id=folder_id)

    def get_folder_by_id(self, folder_id: int) -> Folder | None:
        return self.session.exec(
            select(Folder).where((folder_id == Folder.id) & (Folder.is_deleted == False))
        ).first()

    def get_user_folder_data(self, folder_id: int, user_id: int):
        self.validate_ownership(folder_id=folder_id, user_id=user_id)
        return self.get_folder_by_id(folder_id)
