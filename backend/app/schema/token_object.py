from dataclasses import dataclass

from app.entity.persistent.user import User


@dataclass
class TokenObject:
    user_name: str | None
    email: str | None
    user_id: int | None
    # 会话 id：一次登录的 access/refresh token 共享同一值，刷新访问令牌时沿用旧值，
    # 登出时据此定位并撤销配对的 refresh_token（见 TokenService.revoke_token_session）
    session_id: str | None = None

    @classmethod
    def from_user(cls, user: User, session_id: str | None = None) -> "TokenObject":
        return cls(user_name=user.user_name, email=user.email, user_id=user.id, session_id=session_id)
