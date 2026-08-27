from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from fastapi.exceptions import RequestValidationError, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.constant.environment import PROD
from app.core.config import Config
from . import errors, handler

ENV = Config.app.environment

# 始终注册的异常处理器：[(异常类型, 处理函数), ...]
# FastAPI 按异常的 MRO 查找处理器，与注册顺序无关，因此可按领域分组。
_HANDLERS = [
    # 框架级
    (RequestValidationError, handler.validation_exception_handler),
    (HTTPException, handler.http_exception_handler),
    (StarletteHTTPException, handler.starlette_http_exception_handler),
    (errors.BusinessException, handler.business_exception_handler),
    # 用户
    (errors.UserException, handler.user_exception_handler),
    (errors.UserNotFoundException, handler.user_not_found_exception_handler),
    (errors.UserAlreadyExistsException, handler.user_already_exists_exception_handler),
    # 认证 / Token
    (errors.AuthException, handler.auth_exception_handler),
    (errors.AuthenticateException, handler.authenticate_exception_handler),
    (errors.TokenException, handler.token_exception_handler),
    (errors.TokenExpiredException, handler.token_expired_exception_handler),
    (errors.TokenInvalidException, handler.token_invalid_exception_handler),
    # 文章
    (errors.ArticleException, handler.article_exception_handler),
    (errors.ArticleNotBelongsToUserException, handler.article_not_belongs_to_user_exception_handler),
    (errors.ArticleDeleteFailedException, handler.article_delete_failed_exception_handler),
    # 请求体过大
    (errors.RequestEntityTooLarge, handler.request_entity_too_large_handler),
    # 文件
    (errors.FileException, handler.file_exception_handler),
    (errors.FileUploadException, handler.file_upload_exception_handler),
    (errors.FileUploadSessionExpiredException, handler.file_upload_session_expired_exception_handler),
    (errors.FileUploadSessionNotBelongsToUserException, handler.file_upload_session_not_belongs_to_user_exception_handler),
    (errors.FileUploadSessionsTooMuchException, handler.file_upload_session_too_much_exception_handler),
    (errors.FileUploadNotCompleteException, handler.file_upload_not_complete_exception_handler),
    (errors.ChunkFileAlreadyUploadedException, handler.chunk_file_already_uploaded_exception_handler),
    (errors.ChunkFileHashMismatchException, handler.chunk_file_hash_mismatch_exception_handler),
    (errors.FileSizeInvalidException, handler.file_size_invalid_exception_handler),
    (errors.FileNotBelongsToUserException, handler.file_not_belongs_to_user_exception_handler),
    (errors.FileNameInvalidException, handler.file_name_invalid_exception_handler),
    # ID / 文件夹
    (errors.IdInvalidException, handler.id_invalid_exception_handler),
    (errors.FolderNotBelongsToUserException, handler.folder_not_belongs_to_user_exception),
    (errors.FolderNameInvalidException, handler.folder_name_invalid_exception_handler),
]

# 仅生产环境注册的处理器：开发环境不兜底，便于直接暴露真实异常定位问题。
_PROD_ONLY_HANDLERS = [
    (SQLAlchemyError, handler.sql_alchemy_error_handler),
    (Exception, handler.global_exception_handler),
    (RuntimeError, handler.runtime_error_handler),
    (errors.FileStorageException, handler.file_storage_exception_handler),
    (errors.InternalException, handler.internal_exception_handler),
]


def register_all_errors_and_handlers(app: FastAPI) -> None:
    for exc_type, exc_handler in _HANDLERS:
        app.add_exception_handler(exc_type, exc_handler)

    if ENV == PROD:
        for exc_type, exc_handler in _PROD_ONLY_HANDLERS:
            app.add_exception_handler(exc_type, exc_handler)
