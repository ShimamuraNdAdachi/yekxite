from typing import Final

DB_EXCEPTION_CREATE_ARTICLE_ERROR: Final[str] = "except an error while creating article data"

BUSINESS_EXCEPTION_MESSAGE: Final[str] = "business exception"

INTERNAL_SERVER_ERROR_MESSAGE: Final[str] = "internal server error"

PARAM_VALIDATION_EXCEPTION_MESSAGE: Final[str] = "param validation failed"

USER_NOT_FOUND_EXCEPTION_MESSAGE: Final[str] = "user not found"

USER_EXCEPTION_MESSAGE: Final[str] = "user exception"

AUTH_EXCEPTION_MESSAGE: Final[str] = "auth exception"

TOKEN_EXCEPTION_MESSAGE: Final[str] = "token exception"

TOKEN_EXPIRED_EXCEPTION_MESSAGE: Final[str] = "Token expired or logged out"

TOKEN_INVALID_EXCEPTION_MESSAGE: Final[str] = "Unable to verify credentials"

REFRESH_TOKEN_INVALID_EXCEPTION_MESSAGE: Final[str] = "invalid refresh token"

AUTHENTICATE_EXCEPTION_MESSAGE: Final[str] = "user name,email or password is wrong"

USER_ALREADY_EXISTS_EXCEPTION_MESSAGE: Final[str] = "user already exists"

ARTICLE_EXCEPTION_MESSAGE: Final[str] = "article exception"

ARTICLE_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE: Final[str] = "permission denied"

ARTICLE_DELETE_FAILED_MESSAGE: Final[str] = "delete article failed"

ARTICLE_DELETE_FAILED_DETAIL: Final[str] = "a error occurred while deleting article"

FILE_EXCEPTION_MESSAGE: Final[str] = "file exception"

FILE_UPLOAD_EXCEPTION_MESSAGE: Final[str] = "file upload exception"

FILE_UPLOAD_SESSION_EXPIRED_EXCEPTION_MESSAGE: Final[str] = "file upload session expired"

FILE_UPLOAD_SESSION_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE: Final[str] = "permission denied"

FILE_UPLOAD_SESSION_TOO_MUCH_EXCEPTION_MESSAGE: Final[str] = "too much sessions!"

CHUNK_FILE_ALREADY_UPLOADED_EXCEPTION_MESSAGE: Final[str] = "this chunk already uploaded!"

REQUEST_ENTITY_TOO_LARGE_EXCEPTION_MESSAGE: Final[str] = "request entity too large"

CHUNK_FILE_HASH_MISMATCH_EXCEPTION_MESSAGE: Final[str] = "chunk corrupted"

FILE_UPLOAD_NOT_COMPLETE_EXCEPTION_MESSAGE: Final[str] = "upload incomplete"

FILE_UPLOAD_PROOF_FAILED_EXCEPTION_MESSAGE: Final[str] = "instant upload verification failed"

FILE_UPLOAD_RATE_LIMIT_EXCEPTION_MESSAGE: Final[str] = "too many instant upload requests"

FILE_SIZE_INVALID_EXCEPTION_MESSAGE: Final[str] = "file size invalid!"

FILE_NAME_INVALID_EXCEPTION_MESSAGE: Final[str] = "file name invalid!"

FOLDER_NAME_INVALID_EXCEPTION_MESSAGE: Final[str] = "folder name invalid!"

ID_INVALID_EXCEPTION_MESSAGE: Final[str] = "id invalid"

FILE_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE: Final[str] = "permission denied"

FOLDER_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE: Final[str] = "permission denied"

CALLBACK_PARAM_INVALID_EXCEPTION_MESSAGE: Final[str] = "invalid upload callback params"

PERMISSION_DENIED_EXCEPTION_MESSAGE: Final[str] = "permission denied"

INVALID_PAGINATION_PARAMETERS_EXCEPTION_MESSAGE: Final[str] = "invalid pagination parameters"

FOLDER_ANCESTRY_INVALID_EXCEPTION_MESSAGE: Final[str] = "folder ancestry is invalid or too deep"

STORAGE_ACCESS_DENIED_EXCEPTION_MESSAGE: Final[str] = "object storage access denied"

ENCRYPTION_KEY_UNAVAILABLE_EXCEPTION_MESSAGE: Final[str] = "file encryption key unavailable"
