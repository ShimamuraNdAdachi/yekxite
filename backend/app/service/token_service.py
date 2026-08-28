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
from app.utils.auth import create_access_token, create_refresh_token

DEFAULT_ACCESS_TOKEN_EXPIRY = Config.auth.default_access_token_expiry
DEFAULT_REFRESH_TOKEN_EXPIRY = Config.auth.default_refresh_token_expiry
USER_MAX_LOGIN_LIMIT = Config.auth.user_max_login_limit


class TokenService(BaseService):
    def __init__(self, repository: TokenStore):
        self.repo = repository

    def add_token(self, token: str, value: dict, user_id: int, expire: timedelta, is_refresh: bool,
                  created_at: datetime):
        expire_at = created_at + expire
        token_detail = TokenDetails(
            user_id=user_id,
            key=token,
            value=value,
            expiry=expire_at,
            is_refresh=is_refresh,
            created_at=created_at
        )
        self.repo.save(token, token_detail)

    def get_token(self, token: str) -> TokenDetails | None:
        """根据令牌获取存储的实例（自动过滤过期令牌）"""
        # 先清理过期令牌
        return self.repo.get(token)

    def revoke_token(self, token: str):
        """撤销令牌（删除）"""
        self.repo.delete(token)

    def revoke_tokens(self, tokens: list[str]):
        for token in tokens:
            self.revoke_token(token)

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

    def create_token_pairs_and_store(self, user: User) -> TokenData:
        subject = asdict(TokenObject(user))

        access_token_expiry = timedelta(seconds=DEFAULT_ACCESS_TOKEN_EXPIRY)
        refresh_token_expiry = timedelta(seconds=DEFAULT_REFRESH_TOKEN_EXPIRY)

        access_token = create_access_token(subject=subject, expiry=access_token_expiry)
        refresh_token = create_refresh_token(subject=subject, expiry=refresh_token_expiry)

        if self.get_user_login_count(user.id) > USER_MAX_LOGIN_LIMIT:
            earliest_access_token = self.get_user_earliest_access_token(user.id)
            security_logger.warning(f"login limit exceeded, revoking earliest access token for user_id={user.id}")
            self.revoke_token(earliest_access_token.key)

        self.add_token(
            token=access_token,
            value=subject,
            user_id=user.id,
            expire=access_token_expiry,
            is_refresh=False,
            created_at=datetime.now(timezone.utc)
        )
        self.add_token(
            token=refresh_token,
            value=subject,
            user_id=user.id,
            expire=refresh_token_expiry,
            is_refresh=True,
            created_at=datetime.now(timezone.utc)
        )

        return TokenData.model_validate({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user_id": user.id,
            "user_name": user.user_name,
            "email": user.email
        })
