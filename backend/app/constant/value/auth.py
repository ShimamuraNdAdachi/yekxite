from typing import Final

USER_NAME_MAX_LENGTH: Final[int] = 15
PASSWORD_MAX_LENGTH: Final[int] = 20
PASSWORD_MIN_LENGTH: Final[int] = 3

# JWT 长度远小于该上限，仅用于阻止超长请求体进入解码流程
REFRESH_TOKEN_MAX_LENGTH: Final[int] = 4096

JWT_ALGORITHM: Final[str] = "HS256"

# JWT subject 中承载会话 id 的键：同一会话的 access/refresh token 共享该值，
# 登出时据此把配对的 refresh_token 一并撤销
SESSION_ID_KEY: Final[str] = "session_id"
