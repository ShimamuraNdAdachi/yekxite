from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import SessionDep, require_permission
from app.entity.persistent.user import User
from app.enum.permission import Permission
from app.schema.page import Page
from app.schema.request.role_update import RoleUpdate
from app.schema.response.result_response import ResultResponse
from app.schema.response.user_admin_show import UserAdminShow
from app.service.user_service import UserService
from app.exception.errors import PermissionDeniedException
from app.utils.id import decode_id_or_raise
from app.constant.url import ADMIN_URL, ADMIN_USER_LIST_URL, ADMIN_USER_ROLE_URL

router = APIRouter(prefix=f"/{ADMIN_URL}", tags=["admin"])

AdminUserDep = Annotated[User, Depends(require_permission(Permission.USER_MANAGE))]


@router.get(f"/{ADMIN_USER_LIST_URL}")
def list_users(
        *,
        session: SessionDep,
        current_user: AdminUserDep,
        page: int = 1,
        page_size: int = 10
):
    user_service = UserService(session)
    rows = user_service.list_users(page, page_size)
    total = user_service.get_entity_count()
    items = [UserAdminShow.from_user(user) for user in rows]
    return ResultResponse.ok(
        data=Page[UserAdminShow](items=items, total=total, page=page, page_size=page_size)
    )


@router.post(f"/{ADMIN_USER_LIST_URL}/{{user_id}}/{ADMIN_USER_ROLE_URL}")
def update_user_role(
        *,
        session: SessionDep,
        current_user: AdminUserDep,
        user_id: str,
        role_update: RoleUpdate
):
    decoded_user_id = decode_id_or_raise(user_id)
    if decoded_user_id == current_user.id:
        raise PermissionDeniedException()
    user = UserService(session).update_user_role(decoded_user_id, role_update.role)
    return ResultResponse.ok(data=UserAdminShow.from_user(user))
