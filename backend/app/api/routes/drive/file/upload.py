from fastapi import APIRouter

from app.api.deps import CurrentUser, SessionDep
from app.constant.message.file import (
    GET_FILE_UPLOAD_CONFIG_MESSAGE,
    CREATE_UPLOAD_TASK_SUCCESS,
    CREATE_MULTIPART_UPLOAD_TASK_SUCCESS,
    INSTANT_UPLOAD_CHALLENGE_ISSUED,
    MULTIPART_PART_URLS_ISSUED,
    MULTIPART_UPLOAD_ABORTED,
    UPLOAD_FILE_SUCCESS,
)
from app.constant.url import (
    FILE_UPLOAD_URL,
    FILE_UPLOAD_CONFIG_URL,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
    FILE_UPLOAD_PROOF_URL,
    FILE_UPLOAD_MULTIPART_URL,
    FILE_UPLOAD_MULTIPART_TASK_URL,
    FILE_UPLOAD_MULTIPART_PART_URLS_URL,
    FILE_UPLOAD_MULTIPART_COMPLETE_URL,
    FILE_UPLOAD_MULTIPART_ABORT_URL,
)
from app.core.config import Config
from app.exception.errors import FileUploadException
from app.schema.request.drive_file_upload_request import DriveFileUploadRequest
from app.schema.request.multipart_abort_request import MultipartAbortRequest
from app.schema.request.multipart_complete_request import MultipartCompleteRequest
from app.schema.request.multipart_part_urls_request import MultipartPartUrlsRequest
from app.schema.request.possession_proof_request import PossessionProofRequest
from app.schema.response.result_response import ResultResponse
from app.schema.response.upload_task_created import UploadTaskCreated
from app.service.drive_file_upload_service import DriveFileUploadService

router = APIRouter(prefix=f"/{FILE_UPLOAD_URL}", tags=["upload"])

DEFAULT_CHUNK_SIZE = Config.upload.chunk.default_chunk_size
DEFAULT_MAX_FILE_SIZE = Config.upload.chunk.default_max_file_size
DEFAULT_MAX_CHUNKS = Config.upload.chunk.default_max_chunks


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
            "disallowed_types": [],
            # 秒传总开关：前端据此决定是否计算文件 MD5（关闭时无需内容寻址）
            "instant_upload_enabled": Config.upload.instant_upload_enabled,
            # 客户端加密上传能力（前端据此显示加密开关）
            "encryption_enabled": Config.encryption.enabled,
            "encryption_algorithm": Config.encryption.algorithm,
            "min_part_size": Config.encryption.min_part_size,
            "part_url_batch_size": Config.encryption.default_part_url_batch_size,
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

    return ResultResponse.from_pydantic_object(
        message=CREATE_UPLOAD_TASK_SUCCESS,
        data=UploadTaskCreated(upload_id=task.id, signature=signature),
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


@router.post(f"/{FILE_UPLOAD_MULTIPART_URL}/{FILE_UPLOAD_MULTIPART_TASK_URL}")
def create_multipart_upload_task(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: DriveFileUploadRequest,
):
    """创建加密分片上传任务，返回加密参数与首批分片上传地址。"""
    task, signature, challenge = DriveFileUploadService(session).register_upload_task(
        user_id=current_user.id,
        file_hash=request_data.file_hash,
        file_size=request_data.file_size,
        file_name=request_data.file_name,
        file_info=request_data.file_info,
        parent_folder_id=request_data.parent_folder_id,
        encrypted=True,
    )

    if challenge is not None:
        # 服务层已对加密上传禁用去重；走到这里说明闸门被改坏。宁可显式报错，
        # 也不能让加密上传复用明文对象（静默加密降级）。
        raise FileUploadException(detail="instant upload is not supported for encrypted uploads")

    return ResultResponse.from_pydantic_object(
        message=CREATE_MULTIPART_UPLOAD_TASK_SUCCESS,
        data=UploadTaskCreated(upload_id=task.id, signature=signature),
    )


@router.post(f"/{FILE_UPLOAD_MULTIPART_URL}/{FILE_UPLOAD_MULTIPART_PART_URLS_URL}")
def issue_multipart_part_urls(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: MultipartPartUrlsRequest,
):
    """按批签发分片上传地址（最多 Config.encryption.max_part_url_batch_size 个/次）。"""
    part_urls = DriveFileUploadService(session).issue_part_urls(
        user_id=current_user.id,
        task_id=request_data.upload_id,
        part_numbers=request_data.part_numbers,
    )
    return ResultResponse.ok(
        message=MULTIPART_PART_URLS_ISSUED,
        data={"parts": part_urls},
    )


@router.post(f"/{FILE_UPLOAD_MULTIPART_URL}/{FILE_UPLOAD_MULTIPART_COMPLETE_URL}")
def complete_multipart_upload(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: MultipartCompleteRequest,
):
    """校验并合并 OSS 分片，落地加密文件（幂等）。"""
    file_entity = DriveFileUploadService(session).complete_multipart_upload(
        user_id=current_user.id,
        task_id=request_data.upload_id,
    )
    return ResultResponse.ok(
        message=UPLOAD_FILE_SUCCESS,
        data={"file_id": file_entity.id if file_entity else None, "instant": False},
    )


@router.post(f"/{FILE_UPLOAD_MULTIPART_URL}/{FILE_UPLOAD_MULTIPART_ABORT_URL}")
def abort_multipart_upload(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        request_data: MultipartAbortRequest,
):
    """中止分片上传并清理 OSS 孤儿分片（幂等）。"""
    DriveFileUploadService(session).abort_multipart_upload(
        user_id=current_user.id,
        task_id=request_data.upload_id,
    )
    return ResultResponse.ok(message=MULTIPART_UPLOAD_ABORTED, data={"aborted": True})
