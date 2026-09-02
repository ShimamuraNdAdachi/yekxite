from pydantic import BaseModel, Field, EmailStr
from datetime import datetime
from typing import Any

from app.entity.persistent.user import User
from app.enum.role import Role


class UserResponse(BaseModel):
    id: int | None
    user_name: str | None
    role: Role
    created_at: datetime

    nick_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)

    def __init__(self, user: User, /, **data: Any):
        user_data = {
            "id": user.id,
            "user_name": user.user_name,
            "nick_name": user.nick_name,
            "email": user.email,
            "role": user.role,
            "created_at": user.created_at
        }
        user_data.update(data)
        super().__init__(**user_data)


UserResponse.model_rebuild()
