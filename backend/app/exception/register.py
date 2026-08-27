from fastapi import FastAPI

from sqlalchemy.exc import SQLAlchemyError
from fastapi.exceptions import RequestValidationError, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.constant.environment import PROD
from app.core.config import Config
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
    IdInvalidException,
    InternalException,
    FolderNotBelongsToUserException,
    FileNotBelongsToUserException,
    FileNameInvalidException,
    FolderNameInvalidException
)
from .handler import (
    business_exception_handler,
    validation_exception_handler,
    sql_alchemy_error_handler,
    http_exception_handler,
    global_exception_handler,
    user_exception_handler,
    user_not_found_exception_handler,
    user_already_exists_exception_handler,
    auth_exception_handler,
    authenticate_exception_handler,
    token_exception_handler,
    token_expired_exception_handler,
    token_invalid_exception_handler,
    article_exception_handler,
    article_not_belongs_to_user_exception_handler,
    article_delete_failed_exception_handler,
    runtime_error_handler,
    request_entity_too_large_handler,
    file_exception_handler,
    file_upload_exception_handler,
    file_upload_session_expired_exception_handler,
    file_upload_session_not_belongs_to_user_exception_handler,
    file_upload_session_too_much_exception_handler,
    file_upload_not_complete_exception_handler,
    chunk_file_already_uploaded_exception_handler,
    chunk_file_hash_mismatch_exception_handler,
    file_storage_exception_handler,
    file_size_invalid_exception_handler,
    starlette_http_exception_handler,
    id_invalid_exception_handler,
    internal_exception_handler,
    folder_not_belongs_to_user_exception,
    file_not_belongs_to_user_exception_handler,
    file_name_invalid_exception_handler,
    folder_name_invalid_exception_handler
)
ENV = Config.app.environment

def register_all_errors_and_handlers(app: FastAPI):
    app.add_exception_handler(BusinessException, business_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(SQLAlchemyError, sql_alchemy_error_handler) if ENV == PROD else None
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, global_exception_handler) if ENV == PROD else None
    app.add_exception_handler(RuntimeError, runtime_error_handler) if ENV == PROD else None
    app.add_exception_handler(StarletteHTTPException, starlette_http_exception_handler)

    app.add_exception_handler(UserException, user_exception_handler)
    app.add_exception_handler(UserNotFoundException, user_not_found_exception_handler)
    app.add_exception_handler(UserAlreadyExistsException, user_already_exists_exception_handler)
    app.add_exception_handler(AuthException, auth_exception_handler)
    app.add_exception_handler(AuthenticateException, authenticate_exception_handler)
    app.add_exception_handler(TokenException, token_exception_handler)
    app.add_exception_handler(TokenExpiredException, token_expired_exception_handler)
    app.add_exception_handler(TokenInvalidException, token_invalid_exception_handler)
    app.add_exception_handler(ArticleException, article_exception_handler)
    app.add_exception_handler(ArticleNotBelongsToUserException, article_not_belongs_to_user_exception_handler)
    app.add_exception_handler(ArticleDeleteFailedException, article_delete_failed_exception_handler)
    app.add_exception_handler(RequestEntityTooLarge, request_entity_too_large_handler)
    app.add_exception_handler(FileException, file_exception_handler)
    app.add_exception_handler(FileUploadException, file_upload_exception_handler)
    app.add_exception_handler(FileUploadSessionExpiredException, file_upload_session_expired_exception_handler)
    app.add_exception_handler(FileUploadSessionNotBelongsToUserException,
                              file_upload_session_not_belongs_to_user_exception_handler)
    app.add_exception_handler(FileUploadSessionsTooMuchException, file_upload_session_too_much_exception_handler)
    app.add_exception_handler(FileUploadNotCompleteException, file_upload_not_complete_exception_handler)
    app.add_exception_handler(ChunkFileAlreadyUploadedException, chunk_file_already_uploaded_exception_handler)
    app.add_exception_handler(ChunkFileHashMismatchException, chunk_file_hash_mismatch_exception_handler)
    app.add_exception_handler(FileStorageException, file_storage_exception_handler) if ENV == PROD else None
    app.add_exception_handler(FileSizeInvalidException, file_size_invalid_exception_handler)
    app.add_exception_handler(IdInvalidException, id_invalid_exception_handler)
    app.add_exception_handler(InternalException, internal_exception_handler) if ENV == PROD else None
    app.add_exception_handler(FolderNotBelongsToUserException, folder_not_belongs_to_user_exception)
    app.add_exception_handler(FileNotBelongsToUserException, file_not_belongs_to_user_exception_handler)
    app.add_exception_handler(FileNameInvalidException, file_name_invalid_exception_handler)
    app.add_exception_handler(FolderNameInvalidException, folder_name_invalid_exception_handler)
