from datetime import datetime, timezone

"""
将所有token数据以变量方式存储于服务端，以便使token有状态，可以实现退出登录等功能
"""


class TokenDetails:
    # key=token字符串，value=JWTToken实例
    user_id: int
    key: str
    value: dict
    expiry: datetime
    is_refresh: bool
    created_at: datetime

    def __init__(self, user_id: int, key: str, value: dict, expiry: datetime, is_refresh: bool, created_at: datetime):
        self.user_id = user_id
        self.key = key
        self.value = value
        self.expiry = expiry
        self.is_refresh = is_refresh
        self.created_at = created_at

    def is_expired(self) -> bool:
        """判断令牌是否过期"""
        return datetime.now(timezone.utc) > self.expiry
