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
    # 业务基类兜底：其余 BusinessException 子类（用户/认证/文章/文件等）经 MRO 命中此处理器
    (errors.BusinessException, handler.business_exception_handler),
    # 密钥解包失败需要始终返回结构化信封并记录诊断上下文（开发环境同样注册）
    (errors.EncryptionKeyUnavailableException, handler.encryption_key_unavailable_exception_handler),
    # 需要额外日志/安全告警的领域异常
    (errors.ArticleNotBelongsToUserException, handler.article_not_belongs_to_user_exception_handler),
    (errors.ArticleDeleteFailedException, handler.article_delete_failed_exception_handler),
    (errors.FileUploadSessionNotBelongsToUserException, handler.file_upload_session_not_belongs_to_user_exception_handler),
    (errors.FolderNotBelongsToUserException, handler.folder_not_belongs_to_user_exception),
    (errors.FileNotBelongsToUserException, handler.file_not_belongs_to_user_exception_handler),
]

# 仅生产环境注册的处理器：开发环境不兜底，便于直接暴露真实异常定位问题。
_PROD_ONLY_HANDLERS = [
    (SQLAlchemyError, handler.sql_alchemy_error_handler),
    (Exception, handler.global_exception_handler),
    (RuntimeError, handler.runtime_error_handler),
    (errors.ReadFileError, handler.read_file_error_handler),
    (errors.FileStorageException, handler.file_storage_exception_handler),
    (errors.InternalException, handler.internal_exception_handler),
]


def register_all_errors_and_handlers(app: FastAPI) -> None:
    for exc_type, exc_handler in _HANDLERS:
        app.add_exception_handler(exc_type, exc_handler)

    if ENV == PROD:
        for exc_type, exc_handler in _PROD_ONLY_HANDLERS:
            app.add_exception_handler(exc_type, exc_handler)
