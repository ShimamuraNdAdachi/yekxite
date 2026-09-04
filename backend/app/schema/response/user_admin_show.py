from datetime import datetime

from pydantic import EmailStr, BaseModel, ConfigDict, Field

from app.entity.persistent.user import User
from app.enum.role import Role
from app.schema.encrypted_ID import SecretIDOut


class UserAdminShow(BaseModel):
    id: SecretIDOut
    user_name: str | None = Field(default=None)
    nick_name: str | None = Field(default=None)
    email: EmailStr | None = Field(default=None)
    role: Role
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_user(cls, user: User):
        return cls(
            id=user.id,
            user_name=user.user_name,
            nick_name=user.nick_name,
            email=user.email,
            role=user.role,
            created_at=user.created_at,
        )
