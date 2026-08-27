from typing import Annotated
from fastapi import Depends
from sqlmodel import Session
from fastapi.security import OAuth2PasswordBearer

from app.service.auth_service import AuthService
from app.entity.persistent.user import User
from app.db.session import get_db
from app.constant.url import API_URL, V1_URL, AUTH_URL, SIGN_IN_URL

# AsyncSessionLocal = sessionmaker(
#     async_engine, class_=AsyncSession, expire_on_commit=False
# )
# def get_db() -> Generator[Session, None, None]:
#     engine = get_db_engine()
#     with Session(engine) as session:
#         yield session


oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_IN_URL}")
SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[str, Depends(oauth2_scheme)]


def get_current_user(session: SessionDep, token: TokenDep):
    return AuthService(session).get_current_user_by_token(token)


CurrentUser = Annotated[User, Depends(get_current_user)]

if __name__ == "__main__":
    pass
