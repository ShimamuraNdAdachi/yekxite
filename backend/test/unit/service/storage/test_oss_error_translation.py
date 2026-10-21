"""OSS 403 AccessDenied -> StorageAccessDeniedException 的单元测试。

OSS 返回的 403 往往是后端 RAM 角色缺少对应 Action 的权限（服务端配置问题），
不允许把原始 OperationError 直接冒成没有上下文的 500。
"""
import pytest
from alibabacloud_oss_v2 import exceptions as oss_exceptions
from fastapi import status

from app.exception.errors import StorageAccessDeniedException
from app.service.storage.oss.oss_service import OssService

FAKE_STS = {
    "AccessKeyId": "STS.test-key-id",
    "AccessKeySecret": "test-access-key-secret",
    "SecurityToken": "test-security-token",
}
OBJECT_KEY = "user/1/drive_file/abcdef"
UPLOAD_ID = "oss-upload-id"
REQUEST_ID = "request-123"


def _operation_error(*, status_code: int, code: str, operation: str = "ListParts"):
    service_error = oss_exceptions.ServiceError(
        status_code=status_code,
        code=code,
        message="You have no right to access this object.",
        request_id=REQUEST_ID,
        ec="0003-00000001",
        timestamp="2026-01-01T00:00:00Z",
        request_target=f"GET https://test-bucket.oss-cn-beijing.aliyuncs.com/{OBJECT_KEY}",
    )
    return oss_exceptions.OperationError(name=operation, error=service_error)


class _RaisingClient:
    """任意 SDK 方法被调用时都抛出同一个异常。"""

    def __init__(self, error: Exception):
        self._error = error

    def __getattr__(self, name):
        def _raise(*args, **kwargs):
            raise self._error

        return _raise


def _install_client(monkeypatch, error: Exception) -> None:
    monkeypatch.setattr(OssService, "_sdk_get_sts_credentials", staticmethod(lambda: FAKE_STS))
    monkeypatch.setattr(
        OssService,
        "get_oss_client_by_sts_credentials",
        staticmethod(lambda credentials: _RaisingClient(error)),
    )


@pytest.mark.parametrize(
    "operation, call",
    [
        pytest.param(
            "DeleteObject",
            lambda service: service.delete_object(OBJECT_KEY),
            id="delete-object",
        ),
        pytest.param(
            "GetObjectMeta",
            lambda service: service.object_exists(OBJECT_KEY),
            id="object-exists",
        ),
        pytest.param(
            "GetObject",
            lambda service: service.read_object_range(OBJECT_KEY, None, 0, 16),
            id="read-object-range",
        ),
        pytest.param(
            "InitiateMultipartUpload",
            lambda service: service.initiate_multipart_upload(OBJECT_KEY),
            id="initiate-multipart-upload",
        ),
        pytest.param(
            "ListParts",
            lambda service: service.list_parts(OBJECT_KEY, UPLOAD_ID),
            id="list-parts",
        ),
        pytest.param(
            "CompleteMultipartUpload",
            lambda service: service.complete_multipart_upload(OBJECT_KEY, UPLOAD_ID, [(1, "etag")]),
            id="complete-multipart-upload",
        ),
        pytest.param(
            "AbortMultipartUpload",
            lambda service: service.abort_multipart_upload(OBJECT_KEY, UPLOAD_ID),
            id="abort-multipart-upload",
        ),
    ],
)
def test_oss_403_is_translated_to_business_exception(monkeypatch, operation, call):
    _install_client(monkeypatch, _operation_error(status_code=403, code="AccessDenied", operation=operation))

    with pytest.raises(StorageAccessDeniedException) as exc_info:
        call(OssService())

    exc = exc_info.value
    assert exc.code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert exc.operation == operation
    assert "403 AccessDenied" in exc.detail
    assert REQUEST_ID in exc.detail


def test_abort_treats_no_such_upload_as_success(monkeypatch):
    """upload 已不存在时 abort 是幂等成功，清理任务不应无限重试。"""
    _install_client(monkeypatch, _operation_error(status_code=404, code="NoSuchUpload"))

    OssService().abort_multipart_upload(OBJECT_KEY, UPLOAD_ID)


def test_abort_still_raises_other_404(monkeypatch):
    """只吞 NoSuchUpload，其他 404 不能被误判为清理成功。"""
    error = _operation_error(status_code=404, code="NoSuchKey")
    _install_client(monkeypatch, error)

    with pytest.raises(oss_exceptions.OperationError) as exc_info:
        OssService().abort_multipart_upload(OBJECT_KEY, UPLOAD_ID)

    assert exc_info.value is error


def test_non_403_service_error_is_raised_unchanged(monkeypatch):
    error = _operation_error(status_code=404, code="NoSuchUpload")
    _install_client(monkeypatch, error)

    with pytest.raises(oss_exceptions.OperationError) as exc_info:
        OssService().list_parts(OBJECT_KEY, UPLOAD_ID)

    assert exc_info.value is error


def test_non_service_operation_error_is_raised_unchanged(monkeypatch):
    error = oss_exceptions.OperationError(name="ListParts", error=RuntimeError("boom"))
    _install_client(monkeypatch, error)

    with pytest.raises(oss_exceptions.OperationError) as exc_info:
        OssService().list_parts(OBJECT_KEY, UPLOAD_ID)

    assert exc_info.value is error
