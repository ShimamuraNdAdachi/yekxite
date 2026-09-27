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
    RefreshTokenInvalidException,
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
            """按访问令牌解析当前用户"""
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
    
    def get_current_user_by_access_token(self, token: str):
        """按访问令牌解析当前用户；refresh_token 不能用于访问受保护接口"""
        if decode_token(token) is None:
            raise TokenInvalidException

        token_detail = TokenService(token_repository).get_token(token)  # get_token已实现剔除过期token功能
        if token_detail is None:
            raise TokenExpiredException
        if token_detail.is_expired():
            raise TokenExpiredException
        # 与 refresh_access_token 对称：访问令牌不接受 refresh_token，避免较长的刷新有效期被当成通行证
        if token_detail.is_refresh:
            raise TokenInvalidException

        user = UserService(self.session).get_user_by_id(token_detail.user_id)
        if user is None:
            raise UserNotFoundException

        return user

    def refresh_access_token(self, refresh_token: str) -> str:
        """用刷新令牌换取新的访问令牌；刷新令牌本身保持不变，可重复使用至其过期"""
        # 签名与 exp 校验：过期/被篡改的令牌在该步直接返回 None
        if decode_token(refresh_token) is None:
            raise RefreshTokenInvalidException

        token_service = TokenService(token_repository)
        token_detail = token_service.get_token(refresh_token)  # get_token已实现剔除过期token功能
        # 未签发或已被撤销
        if token_detail is None:
            raise RefreshTokenInvalidException
        # 访问令牌不能当刷新令牌使用，避免绕过较短的访问令牌有效期
        if not token_detail.is_refresh:
            raise RefreshTokenInvalidException

        user = UserService(self.session).get_user_by_id(token_detail.user_id)
        if user is None:
            raise UserNotFoundException

        # 沿用 refresh_token 的会话 id，登出时才能凭新 access_token 撤销该会话
        access_token = token_service.create_and_store_access_token(user, session_id=token_detail.session_id)
        security_logger.info(f"access token refreshed: user_id={user.id}")
        return access_token

    @staticmethod
    def log_out(token: str | None) -> bool:
        token_service = TokenService(token_repository)
        token_detail = token_service.get_token(token) if token else None
        if token_detail is None:
            raise TokenInvalidException

        user_logger.info(f"user logged out: user_id={token_detail.user_id}")
        # 按会话撤销：登出接口只提交 access_token，配对的 refresh_token 必须一并失效，
        # 否则登出后仍能刷新出新的 access_token
        token_service.revoke_token_session(token_detail)
        return True
