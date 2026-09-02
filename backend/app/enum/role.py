from enum import StrEnum


class Role(StrEnum):
    """用户角色枚举"""
    ADMIN = "admin"  # 管理员
    USER = "user"  # 普通用户
    GUEST = "guest"  # 游客
