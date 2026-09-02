from enum import StrEnum

from app.entity.persistent.user import Role


class Permission(StrEnum):
    """系统级权限码（RBAC）"""
    USER_MANAGE = "user:manage"  # 管理用户（查看列表、修改角色）


# 角色 -> 权限集合（代码硬编码，固定角色 + 预留扩展）
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: frozenset({Permission.USER_MANAGE}),
    Role.USER: frozenset(),
    Role.GUEST: frozenset(),
}
