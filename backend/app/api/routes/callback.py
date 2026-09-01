from fastapi import APIRouter, Request

from app.api.deps import SessionDep
from app.constant.url import CALLBACK_URL
from app.schema.response.result_response import ResultResponse
from app.service.upload_callback_service import UploadCallbackService

router = APIRouter(prefix=f"/{CALLBACK_URL}")


@router.post("")
async def callback(request: Request, session: SessionDep):
    await UploadCallbackService.handle(request, session)
    return ResultResponse.ok()
