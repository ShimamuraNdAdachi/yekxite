from pydantic import BaseModel, Field

from app.constant.value.auth import REFRESH_TOKEN_MAX_LENGTH


class TokenRefresh(BaseModel):
    """刷新访问令牌的请求体：仅需携带登录时下发的 refresh_token。"""

    refresh_token: str = Field(min_length=1, max_length=REFRESH_TOKEN_MAX_LENGTH)
