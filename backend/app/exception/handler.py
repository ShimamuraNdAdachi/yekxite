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
    ArticleNotBelongsToUserException,
    ArticleDeleteFailedException,
    FileUploadSessionNotBelongsToUserException,
    FileStorageException,
    ReadFileError,
    InternalException,
    FolderNotBelongsToUserException,
    FileNotBelongsToUserException,
    EncryptionKeyUnavailableException,
)

ENV = Config.app.environment


async def business_exception_handler(request: Request, exc: BusinessException):
    """处理自定义业务异常（未单独注册的 BusinessException 子类统一走这里）"""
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
    """拦截 fastapi 框架抛出的 http 异常，包装成统一结果返回"""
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


async def internal_exception_handler(request: Request, exc: InternalException):
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def encryption_key_unavailable_exception_handler(request: Request, exc: EncryptionKeyUnavailableException):
    """DEK 解包失败：记录 file_id / 版本 / 方案，便于定位是密钥缺失还是数据损坏。"""
    app_logger.error(
        "encryption key unavailable: "
        f"reason={exc.reason} | file_id={exc.file_id} | key_version={exc.key_version} | "
        f"wrapping_scheme={exc.wrapping_scheme} | detail={exc.detail}"
    )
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


async def read_file_error_handler(request: Request, exc: ReadFileError):
    app_logger.error(f"a error occurred while reading file,file path:{exc.file_path},detail:{exc.detail}")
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


async def article_not_belongs_to_user_exception_handler(request: Request, exc: ArticleNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},article id:{exc.article_id} | Horizontal privilege escalation attack(this article do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_upload_session_not_belongs_to_user_exception_handler(request: Request,
                                                                    exc: FileUploadSessionNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},session id:{exc.session_id} | Horizontal privilege escalation attack(this upload session do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def folder_not_belongs_to_user_exception(request: Request, exc: FolderNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},folder id:{exc.folder_id} | Horizontal privilege escalation attack(this folder do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )


async def file_not_belongs_to_user_exception_handler(request: Request, exc: FileNotBelongsToUserException):
    security_logger.info(
        f"【Attack Alert】client IP: {request.state.client_ip} | user id:{exc.user_id},file id:{exc.file_id} | Horizontal privilege escalation attack(this file do not belong to the user) | attack detail: {exc.detail}"
    )
    return ResultResponse.error(
        status_code=exc.code,
        message=exc.message,
        detail=exc.detail if ENV == DEV else None
    )
