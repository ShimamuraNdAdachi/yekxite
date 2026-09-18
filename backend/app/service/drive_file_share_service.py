from sqlmodel import Session, select
from typing import NoReturn
from collections.abc import Sequence

from app.service.common_service import GenericService
from app.entity.persistent.drive_file_share import DriveFileShare
from app.enum.drive_file_share_role import DriveFileShareRole
from app.exception.errors import FileNotBelongsToUserException


class DriveFileShareService(GenericService[DriveFileShare]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=DriveFileShare)

    def check_file_belongs_to_user(
            self,
            drive_file_id: int,
            user_id: int,
            required_roles: frozenset[DriveFileShareRole] | None = None,
    ) -> bool:
        """检查用户对该文件是否持有分享关系。

        required_roles=None 表示任意角色（只读/展示场景）；
        传入角色集合则要求命中其中之一（写/删除场景应要求 OWNER）。
        """
        statement = select(DriveFileShare).where(
            (drive_file_id == DriveFileShare.drive_file_id) & (user_id == DriveFileShare.user_id))
        share = self.session.exec(statement).first()
        if share is None:
            return False
        if required_roles is None:
            return True
        return share.role in required_roles

    def validate_ownership(
            self,
            drive_file_id: int,
            user_id: int,
            required_roles: frozenset[DriveFileShareRole] | None = None,
    ) -> None | NoReturn:
        if not self.check_file_belongs_to_user(
                drive_file_id=drive_file_id, user_id=user_id, required_roles=required_roles):
            raise FileNotBelongsToUserException(user_id=user_id, file_id=drive_file_id)

    def create_owner_share(self, drive_file_id: int, user_id: int) -> DriveFileShare:
        share = DriveFileShare.model_validate({
            "drive_file_id": drive_file_id,
            "user_id": user_id,
            "role": DriveFileShareRole.OWNER,
        })
        return self.create(share)

    def get_user_file_shares(self, user_id: int) -> Sequence[DriveFileShare]:
        statement = select(DriveFileShare).where(user_id == DriveFileShare.user_id)
        return self.session.exec(statement).all()
