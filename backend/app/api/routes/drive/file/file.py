from fastapi import APIRouter

from app.constant.url import FILE_URL
from app.api.deps import SessionDep, CurrentUser
from app.api.routes.drive.file import upload
from app.service.drive_file_service import DriveFileService
from app.schema.encrypted_ID import SecretID
from app.schema.response.result_response import ResultResponse
from app.schema.response.drive_file_show import DriveFileShow
from app.constant.url import GET_FILE_DATA_URL, DELETE_FILE_URL, GET_DOWNLOAD_URL

router = APIRouter(prefix=f"/{FILE_URL}", tags=["file"])
router.include_router(upload.router)


@router.get(f"/{GET_FILE_DATA_URL}")
def get_file_data(session: SessionDep, current_user: CurrentUser, file_id: SecretID):
    resource = DriveFileService(session).get_user_drive_file_with_file_by_id(
        user_id=current_user.id,
        file_id=file_id
    )
    return ResultResponse.ok(
        data=DriveFileShow.from_drive_file_with_file(resource) if resource else None
    )


@router.get(f"/{DELETE_FILE_URL}")
def delete_file(session: SessionDep, current_user: CurrentUser, file_id: SecretID):
    return ResultResponse.result(
        success=DriveFileService(session).mark_user_file_as_deleted(user_id=current_user.id, file_id=file_id)
    )


@router.get(f"/{GET_DOWNLOAD_URL}")
def get_download_url(session: SessionDep, current_user: CurrentUser, file_id: SecretID):
    return ResultResponse.ok(
        data=DriveFileService(session).get_user_file_download_url(user_id=current_user.id, file_id=file_id)
    )
