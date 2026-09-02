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

    def is_expired(self) -> bool:
        """判断令牌是否过期"""
        return datetime.now(timezone.utc) > self.expiry
