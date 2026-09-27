from fastapi import APIRouter, status

from app.api.deps import SessionDep, TokenDep
from app.schema.request.token_refresh import TokenRefresh
from app.schema.request.user_create import UserCreate
from app.schema.request.user_login import UserLogin
from app.schema.response.result_response import ResultResponse
from app.service.auth_service import AuthService
from app.constant.message.auth import LOGIN_SUCCESS, LOGOUT_SUCCESS, REFRESH_TOKEN_SUCCESS, SIGN_UP_SUCCESS
from app.constant.url import AUTH_URL, REFRESH_TOKEN_URL, SIGN_IN_URL, SIGN_UP_URL, LOG_OUT_URL

router = APIRouter(prefix=f"/{AUTH_URL}", tags=["auth"])


@router.post(f"/{SIGN_UP_URL}")
def sign_up(*, session: SessionDep, user_in: UserCreate):
    return ResultResponse.from_pydantic_object(status_code=status.HTTP_201_CREATED, message=SIGN_UP_SUCCESS,
                                               data=AuthService(session).create_user_account(user_in))


@router.post(f"/{SIGN_IN_URL}")
def sign_in(
        *,
        session: SessionDep,
        login_data: UserLogin
):
    return ResultResponse.ok(
        message=LOGIN_SUCCESS,
        data=AuthService(session).log_in(login_data).model_dump()
    )


@router.post(f"/{REFRESH_TOKEN_URL}")
def refresh_token(
        *,
        session: SessionDep,
        token_refresh: TokenRefresh
):
    """用 refresh_token 换取新的 access_token（无需 Authorization 头）"""
    access_token = AuthService(session).refresh_access_token(token_refresh.refresh_token)
    return ResultResponse.ok(
        message=REFRESH_TOKEN_SUCCESS,
        data={"access_token": access_token}
    )


@router.post(f"/{LOG_OUT_URL}")
def log_out(*, token: TokenDep):
    AuthService.log_out(token)
    return ResultResponse.ok(message=LOGOUT_SUCCESS)
