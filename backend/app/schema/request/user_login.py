from pydantic import BaseModel, Field
from app.constant.value.auth import PASSWORD_MAX_LENGTH, USER_NAME_MAX_LENGTH
from app.constant.value.email import EMAIL_MAX_LENGTH


class UserLogin(BaseModel):
    # 包括用户名和邮箱
    unique_identifier: str = Field(
        max_length=EMAIL_MAX_LENGTH if EMAIL_MAX_LENGTH > USER_NAME_MAX_LENGTH else USER_NAME_MAX_LENGTH)
    password: str = Field(max_length=PASSWORD_MAX_LENGTH)
