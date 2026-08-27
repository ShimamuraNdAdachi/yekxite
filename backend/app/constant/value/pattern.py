from typing import Final
from app.constant.value.auth import USER_NAME_MAX_LENGTH

USER_NAME_PATTERN: Final[str] = r'^[a-zA-Z][a-zA-Z0-9_]{0,%d}$' % (USER_NAME_MAX_LENGTH - 1)
EMAIL_PATTERN: Final[str] = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
