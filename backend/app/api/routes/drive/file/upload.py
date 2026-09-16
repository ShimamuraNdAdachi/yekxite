from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.constant.message.file import (
    GET_FILE_UPLOAD_CONFIG_MESSAGE,
    CREATE_UPLOAD_TASK_SUCCESS,
    INSTANT_UPLOAD_CHALLENGE_ISSUED,
    UPLOAD_FILE_SUCCESS,
)
from app.constant.url import (
    FILE_UPLOAD_URL,
    FILE_UPLOAD_CONFIG_URL,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
    FILE_UPLOAD_PROOF_URL,
)
from app.core.config import Config
from app.schema.request.drive_file_upload_request import DriveFileUploadRequest
from app.schema.request.possession_proof_request import PossessionProofRequest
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
        request_data: DriveFileUploadRequest,
):
    task, signature, challenge = DriveFileUploadService(session).register_upload_task(
        user_id=current_user.id,
        file_hash=request_data.file_hash,
        file_size=request_data.file_size,
        file_name=request_data.file_name,
        file_info=request_data.file_info,
        parent_folder_id=request_data.parent_folder_id,
    )

    # 秒传命中：返回持有证明挑战，客户端证明持有内容后才能复用已存在的 OSS 对象
    if challenge is not None:
        return ResultResponse.ok(message=INSTANT_UPLOAD_CHALLENGE_ISSUED, data={"challenge": challenge})

    return ResultResponse.ok(
        message=CREATE_UPLOAD_TASK_SUCCESS,
        data={"upload_id": task.id, "signature": signature},
    )


@router.post(f"/{FILE_UPLOAD_PROOF_URL}")
def create_upload_proof(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: PossessionProofRequest,
):
    DriveFileUploadService(session).complete_instant_upload(
        user_id=current_user.id,
        challenge_token=request_data.challenge_token,
        proof_hash=request_data.proof_hash,
    )
    return ResultResponse.ok(message=UPLOAD_FILE_SUCCESS, data={"instant": True})
