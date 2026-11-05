from fastapi import status
from typing import Any

from app.constant.message.exceptions import *


class ApplicationError(Exception):
    pass


class InternalException(ApplicationError):
    def __init__(self, code: int = status.HTTP_500_INTERNAL_SERVER_ERROR, message: str = INTERNAL_SERVER_ERROR_MESSAGE,
                 detail: Any = None):
        self.code = code
        self.message = message
        self.detail = detail


class BusinessException(ApplicationError):
    """自定义业务异常"""

    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = BUSINESS_EXCEPTION_MESSAGE,
                 detail: Any = None):
        self.code = code
        self.message = message
        self.detail = detail


class UserException(BusinessException):
    """用户异常"""

    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = USER_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class UserNotFoundException(UserException):
    """用户未找到"""

    def __init__(self, code: int = status.HTTP_404_NOT_FOUND, message: str = USER_NOT_FOUND_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class UserAlreadyExistsException(UserException):
    """用户已存在"""

    def __init__(self, code: int = status.HTTP_403_FORBIDDEN, message: str = USER_ALREADY_EXISTS_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class AuthException(BusinessException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = AUTH_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class AuthenticateException(AuthException):
    def __init__(self, code: int = status.HTTP_403_FORBIDDEN, message: str = AUTHENTICATE_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class TokenException(AuthException):
    def __init__(
            self,
            code: int = status.HTTP_400_BAD_REQUEST,
            message: str = TOKEN_EXCEPTION_MESSAGE,
            detail: Any = None,
            headers: dict = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        self.headers = headers


class TokenExpiredException(TokenException):
    def __init__(
            self,
            code: int = status.HTTP_401_UNAUTHORIZED,
            message: str = TOKEN_EXPIRED_EXCEPTION_MESSAGE,
            detail: Any = None,
            headers: dict = None
    ):
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        super().__init__(code=code, message=message, detail=detail, headers=headers)


class TokenInvalidException(TokenException):
    def __init__(
            self,
            code: int = status.HTTP_401_UNAUTHORIZED,
            message: str = TOKEN_INVALID_EXCEPTION_MESSAGE,
            detail: Any = None,
            headers: dict = None
    ):
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        super().__init__(code=code, message=message, detail=detail, headers=headers)


class RefreshTokenInvalidException(TokenException):
    """刷新令牌无效：未签发、已撤销、已过期或传入的并非刷新令牌"""

    def __init__(
            self,
            code: int = status.HTTP_401_UNAUTHORIZED,
            message: str = REFRESH_TOKEN_INVALID_EXCEPTION_MESSAGE,
            detail: Any = None,
            headers: dict = None
    ):
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        super().__init__(code=code, message=message, detail=detail, headers=headers)


class ArticleException(BusinessException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = ARTICLE_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class ArticleDeleteFailedException(ArticleException):
    def __init__(
            self,
            code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
            message: str = ARTICLE_DELETE_FAILED_MESSAGE,
            detail: Any = ARTICLE_DELETE_FAILED_DETAIL
    ):
        super().__init__(code=code, message=message, detail=detail)


class ArticleNotBelongsToUserException(ArticleException):
    """文章id不属于该用户，说明有人绕过前端进行越权攻击，必须记录攻击者账号，ip，请求文章等信息"""

    def __init__(
            self,
            article_id: int,
            user_id: int,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = ARTICLE_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.article_id = article_id
        self.user_id = user_id


class RequestEntityTooLarge(BusinessException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST,
                 message: str = REQUEST_ENTITY_TOO_LARGE_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileException(BusinessException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = FILE_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileUploadException(FileException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST, message: str = FILE_UPLOAD_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileUploadSessionExpiredException(FileUploadException):
    def __init__(self, code: int = status.HTTP_403_FORBIDDEN,
                 message: str = FILE_UPLOAD_SESSION_EXPIRED_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileUploadSessionNotBelongsToUserException(FileUploadException):
    """会话id不属于该用户，说明有人绕过前端进行越权攻击，必须记录攻击者账号，ip，请求会话等信息"""

    def __init__(
            self,
            user_id: int,
            session_id: str,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = FILE_UPLOAD_SESSION_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.user_id = user_id
        self.session_id = session_id


class FileUploadSessionsTooMuchException(FileUploadException):
    def __init__(self, code: int = status.HTTP_429_TOO_MANY_REQUESTS,
                 message: str = FILE_UPLOAD_SESSION_TOO_MUCH_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileUploadNotCompleteException(FileUploadException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST,
                 message: str = FILE_UPLOAD_NOT_COMPLETE_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileUploadProofFailedException(FileUploadException):
    """秒传持有证明校验失败：说明有人仅凭哈希猜内容，需记录攻击者账号等信息"""

    def __init__(
            self,
            user_id: int,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = FILE_UPLOAD_PROOF_FAILED_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.user_id = user_id


class FileUploadRateLimitException(FileUploadException):
    """秒传命中过于频繁，疑似哈希 oracle 探测"""

    def __init__(self, code: int = status.HTTP_429_TOO_MANY_REQUESTS,
                 message: str = FILE_UPLOAD_RATE_LIMIT_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class ChunkFileAlreadyUploadedException(FileUploadException):
    def __init__(self, code: int = status.HTTP_409_CONFLICT,
                 message: str = CHUNK_FILE_ALREADY_UPLOADED_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class ChunkFileHashMismatchException(FileUploadException):
    def __init__(self, code: int = status.HTTP_400_BAD_REQUEST,
                 message: str = CHUNK_FILE_HASH_MISMATCH_EXCEPTION_MESSAGE,
                 detail: Any = None):
        super().__init__(code=code, message=message, detail=detail)


class FileStorageException(InternalException):
    def __init__(self, detail: Any, code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
                 message: str = INTERNAL_SERVER_ERROR_MESSAGE):
        super().__init__(code=code, message=message, detail=detail)


class StorageAccessDeniedException(BusinessException):
    """对象存储拒绝访问：通常是后端凭据/RAM 角色缺少对应 Action 的权限（服务端配置问题）"""

    def __init__(
            self,
            *,
            operation: str,
            detail: Any = None,
            code: int = status.HTTP_503_SERVICE_UNAVAILABLE,
            message: str = STORAGE_ACCESS_DENIED_EXCEPTION_MESSAGE
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.operation = operation


class EncryptionKeyUnavailableException(InternalException):
    """DEK 无法解包：主密钥版本缺失、密钥不匹配、密文损坏或包裹方案不支持。

    这是服务端密钥配置/数据完整性问题（非客户端输入问题），按 500 返回；
    detail 携带可诊断上下文（file_id / key_version / wrapping_scheme / reason）。
    """

    def __init__(
            self,
            *,
            reason: str,
            key_version: int | None,
            wrapping_scheme: str | None,
            file_id: int | None = None,
            extra: dict | None = None,
            code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
            message: str = ENCRYPTION_KEY_UNAVAILABLE_EXCEPTION_MESSAGE,
    ):
        detail = {
            "reason": reason,
            "file_id": file_id,
            "key_version": key_version,
            "wrapping_scheme": wrapping_scheme,
        }
        if extra:
            detail.update(extra)
        super().__init__(code=code, message=message, detail=detail)
        self.reason = reason
        self.key_version = key_version
        self.wrapping_scheme = wrapping_scheme
        self.file_id = file_id


class FileSizeInvalidException(FileUploadException):
    def __init__(
            self,
            *,
            except_size: str,
            actual_size: str,
            code: int = status.HTTP_400_BAD_REQUEST,
            message: str = FILE_SIZE_INVALID_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=f"{message} | expected size:{except_size} | actual size:{actual_size}",
                         detail=detail)


class FileNotBelongsToUserException(FileException):
    def __init__(
            self,
            user_id: int,
            file_id: int,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = FILE_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.user_id = user_id
        self.file_id = file_id


class ReadFileError(InternalException):
    def __init__(
            self,
            *,
            detail: Any,
            code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
            message: str = INTERNAL_SERVER_ERROR_MESSAGE,
            file_path=None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.file_path = file_path


class IdInvalidException(BusinessException):
    def __init__(
            self,
            actual_id: Any,
            code: int = status.HTTP_422_UNPROCESSABLE_CONTENT,
            message: str = ID_INVALID_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=(detail, actual_id))


class FolderNotBelongsToUserException(BusinessException):
    def __init__(
            self,
            user_id: int,
            folder_id: int,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = FOLDER_NOT_BELONGS_TO_USER_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
        self.user_id = user_id
        self.folder_id = folder_id


class FileNameInvalidException(FileException):
    def __init__(
            self,
            file_name: str,
            code: int = status.HTTP_400_BAD_REQUEST,
            message: str = FILE_NAME_INVALID_EXCEPTION_MESSAGE
    ):
        super().__init__(code=code, message=message, detail=f"invalid file name:{file_name}")


class FolderNameInvalidException(BusinessException):
    def __init__(
            self,
            folder_name: str,
            code: int = status.HTTP_400_BAD_REQUEST,
            message: str = FOLDER_NAME_INVALID_EXCEPTION_MESSAGE
    ):
        super().__init__(code=code, message=message, detail=f"invalid folder name:{folder_name}")


class PermissionDeniedException(BusinessException):
    """缺少系统级权限（RBAC）"""

    def __init__(
            self,
            code: int = status.HTTP_403_FORBIDDEN,
            message: str = PERMISSION_DENIED_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)


class InvalidPaginationParamsException(BusinessException):
    """分页参数非法"""

    def __init__(
            self,
            code: int = status.HTTP_400_BAD_REQUEST,
            message: str = INVALID_PAGINATION_PARAMETERS_EXCEPTION_MESSAGE,
            detail: Any = None
    ):
        super().__init__(code=code, message=message, detail=detail)
