from typing import Annotated, Callable
from fastapi import Depends
from sqlmodel import Session
from fastapi.security import OAuth2PasswordBearer

from app.service.auth_service import AuthService
from app.entity.persistent.user import User
from app.db.session import get_db
from app.constant.url import API_URL, V1_URL, AUTH_URL, SIGN_IN_URL
from app.constant.value.auth import TOKEN_MAX_LENGTH
from app.enum.permission import Permission, ROLE_PERMISSIONS
from app.exception.errors import PermissionDeniedException, TokenInvalidException

# AsyncSessionLocal = sessionmaker(
#     async_engine, class_=AsyncSession, expire_on_commit=False
# )
# def get_db() -> Generator[Session, None, None]:
#     engine = get_db_engine()
#     with Session(engine) as session:
#         yield session


oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_IN_URL}")
SessionDep = Annotated[Session, Depends(get_db)]
RawTokenDep = Annotated[str, Depends(oauth2_scheme)]


def get_bearer_token(token: RawTokenDep) -> str:
    """校验 Bearer 令牌长度：超长令牌直接拒绝，不进入解码与令牌存储查询

    ASGI 服务器默认不会因头过长而拒绝（整块到达的完整请求不触发 h11 的缓冲上限），
    故需在此限制，避免超长字符串被完整缓冲/参与哈希。
    """
    if len(token) > TOKEN_MAX_LENGTH:
        raise TokenInvalidException
    return token


TokenDep = Annotated[str, Depends(get_bearer_token)]


def get_current_user(session: SessionDep, token: TokenDep):
    return AuthService(session).get_current_user_by_access_token(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(permission: Permission) -> Callable[[User], User]:
    """依赖工厂：校验当前用户角色是否拥有指定系统级权限，不足则抛 403。"""

    def dependency(current_user: CurrentUser) -> User:
        if permission not in ROLE_PERMISSIONS.get(current_user.role, frozenset()):
            raise PermissionDeniedException()
        return current_user

    return dependency


if __name__ == "__main__":
    pass
