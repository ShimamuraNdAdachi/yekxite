from collections.abc import Sequence

from sqlmodel import Session, select, func

from app.entity.persistent.user import User
from app.enum.role import Role
from app.service.common_service import GenericService
from app.db.decorators import transactional
from app.constant.value.page import MAX_PAGE_SIZE
from app.exception.errors import UserNotFoundException, InvalidPaginationParamsException


class UserService(GenericService[User]):

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=User)

    def get_user_by_id(self, user_id: int) -> User | None:
        return self.session.exec(select(User).where(User.id == user_id)).first()

    def get_user_by_user_name(self, user_name: str) -> User | None:
        return self.session.exec(select(User).where(User.user_name == user_name)).first()

    def get_user_by_email(self, email: str) -> User | None:
        return self.session.exec(select(User).where(User.email == email)).first()

    def is_user_exists_by_user_name(self, user_name: str) -> bool:
        user = self.get_user_by_user_name(user_name)
        return True if user is not None else False

    def is_user_exists_by_email(self, email: str) -> bool:
        if email is None:
            return False
        user = self.get_user_by_email(email)
        return True if user is not None else False

    def is_user_exists_by_id(self, user_id: int) -> bool:
        user = self.get_user_by_id(user_id)
        if user is None:
            return False
        return True

    @transactional()
    def update_user_password_hash(self, user_id: int, password_hash: str) -> User | None:
        user = self.get_user_by_id(user_id)
        user.hashed_password = password_hash
        return user

    def list_users(self, page: int = 1, page_size: int = 10) -> Sequence[User]:
        if page < 1:
            raise InvalidPaginationParamsException(detail=f"page must be >= 1, got {page}")
        if page_size < 1 or page_size > MAX_PAGE_SIZE:
            raise InvalidPaginationParamsException(
                detail=f"page_size must be in [1, {MAX_PAGE_SIZE}], got {page_size}"
            )
        offset = (page - 1) * page_size
        statement = select(User).offset(offset).limit(page_size)
        rows = self.session.exec(statement).all()
        return rows

    @transactional()
    def update_user_role(self, user_id: int, role: Role) -> User:
        user = self.get_user_by_id(user_id)
        if user is None:
            raise UserNotFoundException()
        user.role = role
        return user
