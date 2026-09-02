from pydantic import EmailStr, BaseModel, Field
from datetime import datetime
from typing import Any

from app.entity.persistent.user import User
from app.enum.role import Role


class UserShow(BaseModel):
    user_name: str | None = Field(default=None)
    nick_name: str | None = Field(default=None)
    email: EmailStr | None = Field(default=None)
    role: Role
    created_at: datetime
    updated_at: datetime | None = Field(default=None)

    def __init__(self, user: User, /, **data: Any):
        user_data = {
            "user_name": user.user_name,
            "nick_name": user.nick_name,
            "email": user.email,
            "role": user.role,
            "created_at": user.created_at,
            "updated_at": user.updated_at
        }
        user_data.update(data)
        super().__init__(**user_data)


UserShow.model_rebuild()
