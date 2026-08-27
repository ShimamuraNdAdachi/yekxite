from pydantic import BaseModel, EmailStr


class TokenData(BaseModel):
    access_token: str
    refresh_token: str
    user_id: int
    user_name: str | None
    email: EmailStr | None
