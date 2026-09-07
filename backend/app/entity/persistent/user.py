from datetime import datetime
from pydantic import EmailStr
from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field

from app.schema.request.user_create import UserCreate
from app.utils.auth import get_password_hash
from app.enum.role import Role


class User(SQLModel, table=True):
    __tablename__ = "user"
    id: int | None = Field(default=None, primary_key=True)
    user_name: str | None = Field(unique=True, default=None)
    nick_name: str | None = Field(default=None)
    email: EmailStr | None = Field(default=None, unique=True, index=True)
    hashed_password: str
    role: Role = Field(default=Role.USER)
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))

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
