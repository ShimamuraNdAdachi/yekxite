from pydantic import EmailStr, BaseModel, Field
from app.constant.value.auth import USER_NAME_MAX_LENGTH, PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.constant.value.pattern import USER_NAME_PATTERN
from app.constant.value.email import EMAIL_MAX_LENGTH


class UserCreate(BaseModel):
    user_name: str = Field(
        max_length=USER_NAME_MAX_LENGTH,
        pattern=USER_NAME_PATTERN,
        description="user name rule:start with characters,can include characters,numbers,underline,length:1-15 characters"
    )
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
        description=f"password length:{PASSWORD_MIN_LENGTH}-{PASSWORD_MAX_LENGTH}characters"
    )

    nick_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=EMAIL_MAX_LENGTH)
