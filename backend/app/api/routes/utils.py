from fastapi import APIRouter

from app.schema.response.result_response import ResultResponse
from app.constant.message.utils import ALIVE_MESSAGE
from app.constant.url import UTILS_URL, UTILS_HEALTH_CHECK_URL

router = APIRouter(prefix=f"/{UTILS_URL}", tags=["utils"])


@router.get(f"/{UTILS_HEALTH_CHECK_URL}")
async def health_check():
    return ResultResponse.ok(message=ALIVE_MESSAGE)
