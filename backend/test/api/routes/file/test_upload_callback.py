"""OSS 回调落地链路测试。

此前 handle_callback / UploadCallbackService / parse_callback_form 完全没有测试，
而它是"文件字节直传 OSS 之后唯一把元数据写进库"的路径：
FileEntity + DriveFile + DriveFileShare 都在这里产生。

策略：桩掉 OSS 验签（RSA-MD5 签名与本题无关），其余全部走生产代码。
"""
import pytest
from fastapi import status
from sqlmodel import select

from app.constant.url import API_URL, V1_URL, CALLBACK_URL
from app.core.config import Config
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.drive_file_share import DriveFileShare
from app.entity.persistent.file import FileEntity
from app.entity.persistent.upload_task import UploadTask
from app.enum.drive_file_share_role import DriveFileShareRole
from app.enum.upload_task_status import UploadTaskStatus
from app.repository import rate_limiter as rate_limiter_module
from app.service.storage.storage_service import StorageService
from app.utils.id import decode_id
from test.api.routes.file.test_upload import (
    UPLOAD_BASE,
    _auth,
    _fake_signature,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
)
from test.utils import register_and_login

CALLBACK_URL_PATH = f"/{API_URL}/{V1_URL}/{CALLBACK_URL}"


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    """秒传限流器是模块级单例，用例间必须重置，否则互相污染。"""
    for limiter in (
        rate_limiter_module.instant_upload_user_limiter,
        rate_limiter_module.instant_upload_hash_limiter,
    ):
        limiter._events.clear()
        limiter._calls_since_sweep = 0
    yield
    for limiter in (
        rate_limiter_module.instant_upload_user_limiter,
        rate_limiter_module.instant_upload_hash_limiter,
    ):
        limiter._events.clear()
        limiter._calls_since_sweep = 0


@pytest.fixture(autouse=True)
def _stub_oss_verification(monkeypatch):
    """跳过 OSS 回调验签：本文件验证的是验签之后的落地逻辑。"""

    async def _noop(request):
        return None

    monkeypatch.setattr(StorageService, "verify_callback", _noop)


def _register_task(test_client, token, monkeypatch, *, file_hash, file_size, file_name="cb.bin"):
    """注册上传任务并返回 (object_key, task_id)。"""
    monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
    res = test_client.post(
        f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
        headers=_auth(token),
        json={
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": file_name,
            "file_info": None,
            "parent_folder_id": None,
        },
    )
    assert res.status_code == status.HTTP_200_OK, res.json()
    data = res.json()["data"]
    # 响应中的 upload_id 是加密字符串，这里返回可查库的内部 int
    return data["signature"]["object_key"], decode_id(data["upload_id"])


def _post_callback(test_client, object_key: str, size: int, extra: dict | None = None):
    form = {"object": object_key, "size": str(size)}
    if extra:
        form.update(extra)
    return test_client.post(CALLBACK_URL_PATH, data=form)


class TestCallbackPersistsMetadata:
    def test_creates_file_drive_and_owner_share(self, test_client, db_session, monkeypatch):
        user_name, token = register_and_login(test_client)
        object_key, _ = _register_task(
            test_client, token, monkeypatch, file_hash="a1" * 16, file_size=2048
        )

        res = _post_callback(test_client, object_key, 2048)
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["success"] is True

        db_session.expire_all()
        file_entity = db_session.exec(
            select(FileEntity).where(FileEntity.uri.endswith(object_key))
        ).first()
        assert file_entity is not None, "callback did not persist FileEntity"
        assert file_entity.size == 2048
        assert file_entity.hash == "a1" * 16

        drive_file = db_session.exec(
            select(DriveFile).where(DriveFile.file_id == file_entity.id)
        ).first()
        assert drive_file is not None, "callback did not persist DriveFile"
        assert drive_file.is_deleted is False

        share = db_session.exec(
            select(DriveFileShare).where(DriveFileShare.drive_file_id == drive_file.id)
        ).first()
        assert share is not None, "callback did not persist DriveFileShare"
        assert share.role == DriveFileShareRole.OWNER

    def test_marks_task_completed(self, test_client, db_session, monkeypatch):
        _, token = register_and_login(test_client)
        object_key, task_id = _register_task(
            test_client, token, monkeypatch, file_hash="b2" * 16, file_size=512
        )

        assert _post_callback(test_client, object_key, 512).status_code == status.HTTP_200_OK

        db_session.expire_all()
        task = db_session.get(UploadTask, task_id)
        assert task.status == UploadTaskStatus.COMPLETED

    def test_empty_hash_is_persisted_as_null(self, test_client, db_session, monkeypatch):
        """总开关关闭时前端传空 file_hash：落库必须归一为 NULL，避免空串参与去重。"""
        monkeypatch.setattr(Config.upload, "instant_upload_enabled", False)
        _, token = register_and_login(test_client)
        object_key, _ = _register_task(
            test_client, token, monkeypatch, file_hash="", file_size=128
        )

        res = _post_callback(test_client, object_key, 128)
        assert res.status_code == status.HTTP_200_OK, res.json()

        db_session.expire_all()
        file_entity = db_session.exec(
            select(FileEntity).where(FileEntity.uri.endswith(object_key))
        ).first()
        assert file_entity is not None, "callback did not persist FileEntity"
        assert file_entity.hash is None

    def test_duplicate_callback_is_idempotent(self, test_client, db_session, monkeypatch):
        """OSS 会重试回调：第二次不得重复落地。"""
        _, token = register_and_login(test_client)
        object_key, _ = _register_task(
            test_client, token, monkeypatch, file_hash="c3" * 16, file_size=256
        )

        assert _post_callback(test_client, object_key, 256).status_code == status.HTTP_200_OK
        db_session.expire_all()
        files_after_first = len(db_session.exec(select(FileEntity)).all())

        second = _post_callback(test_client, object_key, 256)
        assert second.status_code == status.HTTP_200_OK
        db_session.expire_all()
        assert len(db_session.exec(select(FileEntity)).all()) == files_after_first


class TestCallbackRejections:
    def test_unknown_object_key_rejected(self, test_client):
        res = _post_callback(test_client, "user/1/drive_file/does-not-exist", 10)
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()

    def test_size_mismatch_rejected(self, test_client, monkeypatch):
        """回调声明的 size 必须与注册任务一致，防止落地错误大小。"""
        _, token = register_and_login(test_client)
        object_key, _ = _register_task(
            test_client, token, monkeypatch, file_hash="d4" * 16, file_size=1000
        )

        res = _post_callback(test_client, object_key, 999)
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()

    def test_missing_required_param_rejected(self, test_client):
        res = test_client.post(CALLBACK_URL_PATH, data={"object": "x"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()

    def test_non_numeric_size_rejected(self, test_client):
        res = test_client.post(CALLBACK_URL_PATH, data={"object": "x", "size": "not-a-number"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
