from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.constant.message.file import GET_FILE_UPLOAD_CONFIG_MESSAGE, UPLOAD_FILE_SUCCESS
from app.constant.url import (
    FILE_UPLOAD_URL,
    FILE_UPLOAD_CONFIG_URL,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
)
from app.core.config import Config
from app.schema.request.oss_upload_task_request import OssUploadTaskRequest
from app.schema.response.result_response import ResultResponse
from app.service.drive_file_upload_service import DriveFileUploadService

router = APIRouter(prefix=f"/{FILE_UPLOAD_URL}", tags=["upload"])

DEFAULT_CHUNK_SIZE = Config.local_storage.chunk.default_chunk_size
DEFAULT_MAX_FILE_SIZE = Config.local_storage.chunk.default_max_file_size
DEFAULT_MAX_CHUNKS = Config.local_storage.chunk.default_max_chunks


@router.get(f"/{FILE_UPLOAD_CONFIG_URL}")
def get_file_upload_config():
    return ResultResponse.ok(
        message=GET_FILE_UPLOAD_CONFIG_MESSAGE,
        data={
            "chunk_size": DEFAULT_CHUNK_SIZE,
            "max_file_size": DEFAULT_MAX_FILE_SIZE,
            "size_units": "B",
            "max_chunks": DEFAULT_MAX_CHUNKS,
            "allowed_types": ["video/mp4", "application/zip"],
            "disallowed_types": []
        }
    )


@router.post(f"/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}")
def create_upload_task(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: OssUploadTaskRequest,
):
    task, signature = DriveFileUploadService(session).register_upload_task(
        user_id=current_user.id,
        file_hash=request_data.file_hash,
        file_size=request_data.file_size,
        file_name=request_data.file_name,
        file_info=request_data.file_info,
        parent_folder_id=request_data.parent_folder_id,
    )

    if task is None:
        # 秒传命中：内容已存在，直接绑定，无需再上传
        return ResultResponse.ok(message=UPLOAD_FILE_SUCCESS, data={"instant": True})

    return ResultResponse.ok(
        message=GET_FILE_UPLOAD_CONFIG_MESSAGE,
        data={"upload_id": task.id, "signature": signature},
    )
