from sqlalchemy.exc import SQLAlchemyError
from fastapi.exceptions import RequestValidationError, HTTPException
from fastapi import Request
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.constant.environment import DEV
from app.core.config import Config
from app.schema.response.result_response import ResultResponse
from app.constant.message.exceptions import INTERNAL_SERVER_ERROR_MESSAGE, PARAM_VALIDATION_EXCEPTION_MESSAGE
from app.core.logger import app_logger, security_logger, db_logger
from .errors import (
    BusinessException,
    UserException,
    UserNotFoundException,
    UserAlreadyExistsException,
    AuthException,
    AuthenticateException,
    TokenException,
    TokenExpiredException,
    TokenInvalidException,
    ArticleException,
    ArticleNotBelongsToUserException,
    ArticleDeleteFailedException,
    RequestEntityTooLarge,
    FileException,
    FileUploadException,
    FileUploadSessionExpiredException,
    FileUploadSessionNotBelongsToUserException,
    FileUploadSessionsTooMuchException,
    FileUploadNotCompleteException,
    ChunkFileAlreadyUploadedException,
    ChunkFileHashMismatchException,
    FileStorageException,
    FileSizeInvalidException,
    ReadFileError,
    IdInvalidException,
    InternalException,
    FolderNotBelongsToUserException,
    FileNotBelongsToUserException,
    FileNameInvalidException,
    FolderNameInvalidException
)

ENV = Config.app.environment


async def business_exception_handler(request: Request, exc: BusinessException):
    """处理自定义业务异常"""
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理请求参数验证失败的异常"""
    return ResultResponse.bad_request(
        message=PARAM_VALIDATION_EXCEPTION_MESSAGE,
        detail=exc.errors() if ENV == DEV else None
    )


async def runtime_error_handler(request: Request, exc: RuntimeError):
    app_logger.error(f"runtime error:{str(exc)}")
    return ResultResponse.internal_server_error(
        message=INTERNAL_SERVER_ERROR_MESSAGE,
        detail=str(exc) if ENV == DEV else None
    )


async def sql_alchemy_error_handler(request: Request, exc: SQLAlchemyError):
    db_logger.error(f"database error,detail:{str(exc)}", exc_info=True)
    return ResultResponse.internal_server_error(
        message=INTERNAL_SERVER_ERROR_MESSAGE,
        detail=str(exc) if ENV == DEV else None
    )


async def http_exception_handler(request, exc: HTTPException):
    """拦截一些fastapi框架抛出的http异常，对结果进行包装成统一结果类返回处理"""
    return ResultResponse.error(
        status_code=exc.status_code,
        message=exc.detail
    )


async def starlette_http_exception_handler(request, exc: StarletteHTTPException):
    return ResultResponse.error(
        status_code=exc.status_code,
        message=exc.detail
    )


async def global_exception_handler(request: Request, exc: Exception):
    """全局兜底异常处理器，捕获所有未被处理的异常"""
    app_logger.error(f"exception uncaught: {exc}", exc_info=True)

    return ResultResponse.internal_server_error(
        message=INTERNAL_SERVER_ERROR_MESSAGE,
        detail=str(exc) if ENV == DEV else None
    )


async def user_exception_handler(request: Request, exc: UserException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def user_not_found_exception_handler(request: Request, exc: UserNotFoundException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def user_already_exists_exception_handler(request: Request, exc: UserAlreadyExistsException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def auth_exception_handler(request: Request, exc: AuthException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def authenticate_exception_handler(request: Request, exc: AuthenticateException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def token_exception_handler(request: Request, exc: TokenException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def token_expired_exception_handler(request: Request, exc: TokenExpiredException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def token_invalid_exception_handler(request: Request, exc: TokenInvalidException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def article_exception_handler(request: Request, exc: ArticleException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def article_not_belongs_to_user_exception_handler(request: Request, exc: ArticleNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},article id:{exc.article_id} | Horizontal privilege escalation attack(this article do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def article_delete_failed_exception_handler(request: Request, exc: ArticleDeleteFailedException):
    app_logger.error(exc.detail)
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def request_entity_too_large_handler(request: Request, exc: RequestEntityTooLarge):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_exception_handler(request: Request, exc: FileException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_exception_handler(request: Request, exc: FileUploadException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_session_expired_exception_handler(request: Request, exc: FileUploadSessionExpiredException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_session_not_belongs_to_user_exception_handler(request: Request,
                                                                    exc: FileUploadSessionNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},article id:{exc.session_id} | Horizontal privilege escalation attack(this upload session do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_session_too_much_exception_handler(request: Request, exc: FileUploadSessionsTooMuchException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_not_complete_exception_handler(request: Request, exc: FileUploadNotCompleteException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def chunk_file_already_uploaded_exception_handler(request: Request, exc: ChunkFileAlreadyUploadedException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def chunk_file_hash_mismatch_exception_handler(request: Request, exc: ChunkFileHashMismatchException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_storage_exception_handler(request: Request, exc: FileStorageException):
    app_logger.error(f"writing file failed,detail:{exc.detail}", exc_info=True)
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_size_invalid_exception_handler(request: Request, exc: FileSizeInvalidException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def read_file_error_handler(request: Request, exc: ReadFileError):
    app_logger.error(f"a error occurred while reading file,file path:{exc.file_path},detail:{exc.detail}")
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def id_invalid_exception_handler(request: Request, exc: IdInvalidException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def internal_exception_handler(request: Request, exc: InternalException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def folder_not_belongs_to_user_exception(request: Request, exc: FolderNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},article id:{exc.folder_id} | Horizontal privilege escalation attack(this folder do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_not_belongs_to_user_exception_handler(request: Request, exc: FileNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},article id:{exc.file_id} | Horizontal privilege escalation attack(this file do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_name_invalid_exception_handler(request: Request, exc: FileNameInvalidException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def folder_name_invalid_exception_handler(request: Request, exc: FolderNameInvalidException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )
