from fastapi import APIRouter, status
from app.api.deps import CurrentUser

from app.schema.response.user_show import UserShow
from app.schema.response.result_response import ResultResponse
from app.constant.url import USER_URL, USER_ME_URL

router = APIRouter(prefix=f"/{USER_URL}", tags=["user"])


@router.post(f"/{USER_ME_URL}")
def get_user(*, current_user: CurrentUser):
    return ResultResponse.from_pydantic_object(status_code=status.HTTP_200_OK, data=UserShow(current_user))
