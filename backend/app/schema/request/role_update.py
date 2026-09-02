from pydantic import BaseModel

from app.enum.role import Role


class RoleUpdate(BaseModel):
    role: Role
