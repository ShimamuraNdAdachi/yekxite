from datetime import datetime
from enum import StrEnum
from pydantic import EmailStr
from sqlmodel import SQLModel, Field

from app.schema.request.user_create import UserCreate
from app.utils.auth import get_password_hash


class Role(StrEnum):
    """用户角色枚举"""
    ADMIN = "admin"  # 管理员
    USER = "user"  # 普通用户
    GUEST = "guest"  # 游客


class User(SQLModel, table=True):
    __tablename__ = "user"
    id: int | None = Field(default=None, primary_key=True)
    user_name: str | None = Field(unique=True, default=None)
    nick_name: str | None = Field(default=None)
    email: EmailStr | None = Field(default=None, unique=True, index=True)
    hashed_password: str
    role: Role = Field(default=Role.USER)
    created_at: datetime
    updated_at: datetime | None = Field(default=None)

    @classmethod
    def from_user_create(cls, user_create: UserCreate, created_at: datetime):
        data = user_create.model_dump()

        return cls(
            user_name=data["user_name"],
            nick_name=data["nick_name"],
            email=data["email"],
            hashed_password=get_password_hash(data["password"]),
            created_at=created_at
        )


if __name__ == "__main__":
    print(1)
