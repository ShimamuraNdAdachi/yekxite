import datetime
from datetime import datetime, timezone

from app.schema.request.user_login import UserLogin
from app.schema.response.user_response import UserResponse
from app.schema.response.token_data import TokenData
from app.schema.request.user_create import UserCreate
from app.entity.persistent.user import User
from app.service.user_service import UserService
from app.service.common_service import SessionService
from app.service.token_service import TokenService
from app.utils.str_regex import check_user_unique_identifier
from app.db.decorators import transactional
from app.core.logger import user_logger, security_logger
from app.repository.token_store import token_repository

from app.utils.auth import (
    verify_password,
    decode_token
)
from app.exception.errors import (
    AuthenticateException,
    TokenInvalidException,
    TokenExpiredException,
    UserNotFoundException,
    UserAlreadyExistsException
)


class AuthService(SessionService):

    def authenticate(self, user_login: UserLogin) -> User:
        user = None
        authenticate_exception = AuthenticateException
        identifier = user_login.unique_identifier
        identifier_type = check_user_unique_identifier(identifier)
        password = user_login.password

        if identifier_type is None:
            security_logger.warning(f"login failed: invalid identifier format, identifier={identifier!r}")
            raise authenticate_exception

        if identifier_type == "email":
            user = UserService(self.session).get_user_by_email(identifier)
        elif identifier_type == "user_name":
            user = UserService(self.session).get_user_by_user_name(identifier)

        if user is None:
            security_logger.warning(f"login failed: identifier not found, identifier={identifier!r}")
            raise authenticate_exception

        password_verified, update_password_hash = verify_password(password, user.hashed_password)
        if not password_verified:
            security_logger.warning(f"login failed: incorrect password, user_id={user.id}")
            raise authenticate_exception
        if update_password_hash:
            UserService(self.session).update_user_password_hash(user.id, update_password_hash)

        return user

    def log_in(self, user_login: UserLogin) -> TokenData:
        user = self.authenticate(user_login)
        user_logger.info(f"user logged in: user_name={user.user_name}, user_id={user.id}")
        return TokenService(token_repository).create_token_pairs_and_store(user)

    @transactional()
    def create_user_account(self, user_create: UserCreate) -> UserResponse:
        user_exists = UserService(self.session).is_user_exists_by_user_name(user_create.user_name)
        email_exists = UserService(self.session).is_user_exists_by_email(user_create.email)

        exc = UserAlreadyExistsException
        if user_exists:
            raise exc
        if email_exists:
            raise exc

        user = UserService(self.session).create(
            obj_in=User.from_user_create(user_create=user_create, created_at=datetime.now(timezone.utc)))

        user_logger.info(f"successful registered user:{user.user_name},user id:{user.id},user email:{user.email}")

        return UserResponse(user)

    def get_current_user_by_token(self, token: str):
        if decode_token(token) is None:
            raise TokenInvalidException

        token_detail = TokenService(token_repository).get_token(token)  # get_token已实现剔除过期token功能
        if token_detail is None:
            raise TokenExpiredException
        if token_detail.is_expired():
            raise TokenExpiredException

        user = UserService(self.session).get_user_by_id(token_detail.user_id)
        if user is None:
            raise UserNotFoundException

        return user

    @staticmethod
    def log_out(token: str | None) -> bool:
        token_service = TokenService(token_repository)
        token_detail = token_service.get_token(token) if token else None
        if token_detail is None:
            raise TokenInvalidException

        user_logger.info(f"user logged out: user_id={token_detail.user_id}")
        token_service.revoke_token(token)
        return True
