from fastapi import APIRouter

from app.api.deps import SessionDep, CurrentUser
from app.schema.encrypted_ID import SecretID
from app.schema.response.result_response import ResultResponse
from app.schema.response.folder_show import FolderShow
from app.schema.response.directory_item_show import DirectoryItemShow
from app.schema.request.folder_create import FolderCreate
from app.service.folder_service import FolderService
from app.service.drive_file_service import DriveFileService
from app.constant.url import CREATE_FOLDER_URL, FOLDER_URL, GET_FOLDER_DATA_URL, DELETE_FOLDER_URL
from app.constant.message.file import ROOT_FOLDER_NAME
from app.utils.id import decode_id_or_raise

router = APIRouter(prefix=f"/{FOLDER_URL}", tags=["folder"])


@router.post(f"/{CREATE_FOLDER_URL}")
def create_folder(session: SessionDep, current_user: CurrentUser, folder_create: FolderCreate):
    folder = FolderService(session).create_user_folder(user_id=current_user.id,
                                                       folder_name=folder_create.folder_name,
                                                       folder_parent_id=folder_create.parent_id)
    return ResultResponse.ok(
        data=FolderShow.from_folder(folder)
    )


@router.get("/{folder_id}/items")
def show_items(session: SessionDep, current_user: CurrentUser, folder_id: str):
    decoded_folder_id = None if folder_id == ROOT_FOLDER_NAME else decode_id_or_raise(folder_id)
    folder_service = FolderService(session)
    bundle = DirectoryItemShow.get_folder_manifest(
        folder_data=folder_service.get_user_subfolders(user_id=current_user.id,
                                                        folder_id=decoded_folder_id),
        file_data=DriveFileService(session).get_user_drive_file_with_file_by_folder(folder_id=decoded_folder_id,
                                                                                    user_id=current_user.id),
        breadcrumbs=folder_service.get_folder_path_breadcrumbs(user_id=current_user.id,
                                                               folder_id=decoded_folder_id)
    )

    return ResultResponse.ok(
        data=bundle
    )


@router.get(f"/{GET_FOLDER_DATA_URL}")
def get_folder_data(session: SessionDep, current_user: CurrentUser, folder_id: SecretID):
    folder = FolderService(session).get_user_folder_data(folder_id=folder_id, user_id=current_user.id)
    return ResultResponse.ok(
        data=FolderShow.from_folder(folder) if folder else None
    )


@router.get(f"/{DELETE_FOLDER_URL}")
def delete_folder(session: SessionDep, current_user: CurrentUser, folder_id: SecretID):
    return ResultResponse.result(
        success=FolderService(session).mark_user_folder_as_deleted(user_id=current_user.id, folder_id=folder_id)
    )
