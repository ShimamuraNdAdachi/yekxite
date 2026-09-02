from pydantic import BaseModel

from app.entity.persistent.user import Role


class RoleUpdate(BaseModel):
    role: Role
