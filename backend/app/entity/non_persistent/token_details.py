from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class TokenDetails:
    """所有 token 数据以变量方式存储于服务端，以便 token 有状态，可实现退出登录等功能"""

    # key=token字符串，value=JWTToken实例
    user_id: int
    key: str
    value: dict
    expiry: datetime
    is_refresh: bool
    created_at: datetime
    # 会话 id：与 value（令牌 subject）中的 session_id 一致，便于按会话批量撤销配对的令牌
    session_id: str | None = None

    def is_expired(self) -> bool:
        """判断令牌是否过期"""
        return datetime.now(timezone.utc) > self.expiry
