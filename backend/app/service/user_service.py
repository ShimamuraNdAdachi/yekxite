from sqlmodel import Session, select

from app.entity.persistent.user import User
from app.service.common_service import GenericService
from app.db.decorators import transactional


class UserService(GenericService[User]):

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=User)

    # def execute_and_get(self, statement: Select[User]) -> User | None:
    #     result = self.session.exec(statement)
    #     user = result.first()
    #     return user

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
        # self.session.add(user)
        return user
        # try:
        #     user.hashed_password = password_hash
        #     self.session.add(user)
        #     return user
        # except Exception as e:
        #     self.session.rollback()
        #     raise e

    # def authenticate(self, user_login: UserLogin) -> User | None:
    #     user = None
    #     identifier = user_login.unique_identifier
    #     identifier_type = check_user_unique_identifier(identifier)
    #     password = user_login.password
    #
    #     if identifier_type is None:
    #         return None
    #
    #     if identifier_type == "email":
    #         user = UserService(self.session).get_by_email(identifier)
    #     elif identifier_type == "user_name":
    #         user = UserService(self.session).get_by_user_name(identifier)
    #
    #     if user is None:
    #         return None
    #
    #     password_verified, update_password_hash = verify_password(password, user.hashed_password)
    #     if not password_verified:
    #         return None
    #     if update_password_hash:
    #         self.update_password_hash(user, update_password_hash)
    #
    #     return user
