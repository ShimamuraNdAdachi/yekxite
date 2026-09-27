from datetime import datetime, timedelta, timezone
from dataclasses import asdict
from operator import attrgetter

from app.service.common_service import BaseService
from app.entity.non_persistent.token_details import TokenDetails
from app.entity.persistent.user import User
from app.core.config import Config
from app.core.logger import security_logger
from app.repository.token_store import TokenStore
from app.schema.response.token_data import TokenData
from app.schema.token_object import TokenObject
from app.utils.auth import create_access_token, create_refresh_token, generate_session_id, get_session_id

DEFAULT_ACCESS_TOKEN_EXPIRY = Config.auth.default_access_token_expiry
DEFAULT_REFRESH_TOKEN_EXPIRY = Config.auth.default_refresh_token_expiry
USER_MAX_LOGIN_LIMIT = Config.auth.user_max_login_limit


class TokenService(BaseService):
    def __init__(self, repository: TokenStore):
        self.repo = repository

    def add_token(self, token: str, value: dict, user_id: int, expire: timedelta, is_refresh: bool,
                  created_at: datetime, session_id: str | None = None):
        expire_at = created_at + expire
        token_detail = TokenDetails(
            user_id=user_id,
            key=token,
            value=value,
            expiry=expire_at,
            is_refresh=is_refresh,
            created_at=created_at,
            session_id=session_id
        )
        self.repo.save(token, token_detail)

    def get_token(self, token: str) -> TokenDetails | None:
        """根据令牌获取存储的实例"""
        return self.repo.get(token)

    def revoke_token(self, token: str):
        """撤销令牌（删除）"""
        self.repo.delete(token)

    def revoke_tokens(self, tokens: list[str]):
        for token in tokens:
            self.revoke_token(token)

    def revoke_token_session(self, token_detail: TokenDetails) -> list[str]:
        """撤销该令牌所属会话的全部令牌（access + refresh），返回被撤销的令牌列表

        登出接口只提交 access_token，refresh_token 需按会话 id 反查。
        会话 id 以令牌 subject 中的声明为准；缺失时（旧令牌）退化为只撤销自身。
        """
        session_id = get_session_id(token_detail.value)
        if session_id is None:
            self.revoke_token(token_detail.key)
            return [token_detail.key]

        session_tokens = [detail.key for detail in self.get_user_tokens_details(token_detail.user_id)
                          if get_session_id(detail.value) == session_id]
        self.revoke_tokens(session_tokens)
        return session_tokens

    def get_user_access_tokens_details(self, user_id: int) -> list[TokenDetails]:
        return [jwt_obj for jwt_obj in self.repo.get_all_items() if
                jwt_obj.user_id == user_id and not jwt_obj.is_refresh]

    def get_user_access_tokens(self, user_id: int) -> list[str]:
        return [token.key for token in self.get_user_access_tokens_details(user_id)]

    def get_user_earliest_access_token(self, user_id: int):
        access_tokens = self.get_user_access_tokens_details(user_id)
        return min(access_tokens, key=attrgetter('created_at'))

    def get_user_refresh_tokens_details(self, user_id: int) -> list[TokenDetails]:
        return [jwt_obj for jwt_obj in self.repo.get_all_items() if jwt_obj.user_id == user_id and jwt_obj.is_refresh]

    def get_user_refresh_tokens(self, user_id: int) -> list[str]:
        return [token.key for token in self.get_user_refresh_tokens_details(user_id)]

    def get_user_tokens_details(self, user_id: int) -> list[TokenDetails]:
        """获取某个用户的所有有效令牌（可选，用于多端登录管理）"""
        return self.get_user_access_tokens_details(user_id) + self.get_user_refresh_tokens_details(user_id)

    def get_user_tokens(self, user_id: int) -> list[str]:
        return [token.key for token in self.get_user_tokens_details(user_id)]

    def revoke_access_tokens_by_user_id(self, user_id: int):
        self.revoke_tokens(self.get_user_access_tokens(user_id))

    def revoke_refresh_tokens_by_user_id(self, user_id: int):
        self.revoke_tokens(self.get_user_refresh_tokens(user_id))

    def revoke_tokens_by_user_id(self, user_id: int):
        self.revoke_access_tokens_by_user_id(user_id), self.revoke_refresh_tokens_by_user_id(user_id)

    def get_user_login_count(self, user_id: int) -> int:
        return len(self.get_user_access_tokens_details(user_id))

    def _revoke_earliest_session(self, user_id: int):
        """会话数达到上限时，吊销最早签发的那个会话（access + refresh 一并撤销），
        避免令牌存储无限增长，也避免被吊销的会话靠 refresh_token 复活"""
        if self.get_user_login_count(user_id) < USER_MAX_LOGIN_LIMIT:
            return

        earliest_access_token = self.get_user_earliest_access_token(user_id)
        security_logger.warning(f"login limit exceeded, revoking earliest session for user_id={user_id}")
        self.revoke_token_session(earliest_access_token)

    def create_and_store_access_token(self, user: User, session_id: str | None = None) -> str:
        """基于用户签发新的访问令牌并落入存储，返回令牌字符串

        传入的 session_id 会被写进 subject：刷新访问令牌时沿用原 refresh_token 的会话 id，
        这样登出仍能撤销整个会话。
        """
        subject = asdict(TokenObject.from_user(user, session_id=session_id))

        access_token_expiry = timedelta(seconds=DEFAULT_ACCESS_TOKEN_EXPIRY)
        created_at = datetime.now(timezone.utc)
        access_token = create_access_token(subject=subject, expiry=access_token_expiry)

        self._revoke_earliest_session(user.id)
        self.add_token(
            token=access_token,
            value=subject,
            user_id=user.id,
            expire=access_token_expiry,
            is_refresh=False,
            created_at=created_at,
            session_id=session_id
        )

        return access_token

    def create_token_pairs_and_store(self, user: User) -> TokenData:
        session_id = generate_session_id()
        subject = asdict(TokenObject.from_user(user, session_id=session_id))

        access_token_expiry = timedelta(seconds=DEFAULT_ACCESS_TOKEN_EXPIRY)
        refresh_token_expiry = timedelta(seconds=DEFAULT_REFRESH_TOKEN_EXPIRY)

        created_at = datetime.now(timezone.utc)
        access_token = create_access_token(subject=subject, expiry=access_token_expiry)
        refresh_token = create_refresh_token(subject=subject, expiry=refresh_token_expiry)

        self._revoke_earliest_session(user.id)

        self.add_token(
            token=access_token,
            value=subject,
            user_id=user.id,
            expire=access_token_expiry,
            is_refresh=False,
            created_at=created_at,
            session_id=session_id
        )
        self.add_token(
            token=refresh_token,
            value=subject,
            user_id=user.id,
            expire=refresh_token_expiry,
            is_refresh=True,
            created_at=created_at,
            session_id=session_id
        )

        return TokenData.model_validate({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user_id": user.id,
            "user_name": user.user_name,
            "email": user.email
        })
