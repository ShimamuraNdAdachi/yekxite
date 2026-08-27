import uuid
import jwt

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher
from typing import Any
from datetime import timedelta, datetime, timezone

from app.core.config import Config
from app.constant.value.auth import JWT_ALGORITHM

DEFAULT_ACCESS_TOKEN_EXPIRY = Config.auth.default_access_token_expiry
DEFAULT_REFRESH_TOKEN_EXPIRY = Config.auth.default_refresh_token_expiry
JWT_SECRET_KEY = Config.JWT_SECRET_KEY

password_hash = PasswordHash(
    (
        Argon2Hasher(),
        BcryptHasher(),
    )
)


def verify_password(
        plain_password: str, hashed_password: str
) -> tuple[bool, str | None]:
    return password_hash.verify_and_update(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return password_hash.hash(password)


def _create_token(*, subject: Any, expiry: timedelta = None, refresh: bool = False) -> str:
    payload = {
        "data": subject,
        "exp": datetime.now(timezone.utc) + expiry,
        "jti": str(uuid.uuid4()),
        "refresh": refresh
    }

    token = jwt.encode(
        payload=payload,
        key=JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )
    return token


def create_access_token(*, subject: Any, expiry: timedelta = None) -> str:
    """
    创建访问令牌
    :param subject: Token 中携带的核心数据
    :param expiry: 过期时间间隔（可选，默认使用配置的访问令牌过期时间）
    :return: 访问令牌字符串
    """
    return _create_token(
        subject=subject,
        expiry=expiry if expiry is not None else timedelta(seconds=DEFAULT_ACCESS_TOKEN_EXPIRY),
        refresh=False
    )


def create_refresh_token(*, subject: Any, expiry: timedelta = None) -> str:
    """
    创建刷新令牌
    :param subject: Token 中携带的核心数据
    :param expiry: 过期时间间隔（可选，默认使用配置的刷新令牌过期时间）
    :return: 刷新令牌字符串
    """
    return _create_token(
        subject=subject,
        expiry=expiry if expiry is not None else timedelta(seconds=DEFAULT_REFRESH_TOKEN_EXPIRY),
        refresh=True
    )


def decode_token(token: str):
    try:
        token_data = jwt.decode(
            jwt=token,
            key=JWT_SECRET_KEY,
            algorithms=JWT_ALGORITHM
        )

        return token_data
    except jwt.PyJWTError as e:
        return None
