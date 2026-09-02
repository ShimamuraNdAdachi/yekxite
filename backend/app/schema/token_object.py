from dataclasses import dataclass

from app.entity.persistent.user import User


@dataclass
class TokenObject:
    user_name: str | None
    email: str | None
    user_id: int | None

    @classmethod
    def from_user(cls, user: User) -> "TokenObject":
        return cls(user_name=user.user_name, email=user.email, user_id=user.id)
