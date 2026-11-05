"""加密分片上传（客户端 AES-GCM + OSS Multipart Upload）链路测试。

覆盖四个新接口：/multipart/task、/part-urls、/complete、/abort，以及
加密闸门、秒传去重旁路、OSS 表单回调护栏、下载解密元数据。

策略：桩掉所有 OSS 网络调用（initiate/presign/list/complete/abort），
其余全部走生产代码 —— 分片权威校验、落地、任务状态机都是被测对象。
"""
import asyncio
import base64
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import status
from sqlmodel import select

from app.constant.message.exceptions import STORAGE_ACCESS_DENIED_EXCEPTION_MESSAGE
from app.constant.url import (
    API_URL,
    V1_URL,
    CALLBACK_URL,
    DRIVE_URL,
    FOLDER_URL,
    FILE_URL,
    FILE_UPLOAD_URL,
    FILE_UPLOAD_MULTIPART_URL,
    FILE_UPLOAD_MULTIPART_TASK_URL,
    FILE_UPLOAD_MULTIPART_PART_URLS_URL,
    FILE_UPLOAD_MULTIPART_COMPLETE_URL,
    FILE_UPLOAD_MULTIPART_ABORT_URL,
    GET_DOWNLOAD_URL,
    GET_FILE_DATA_URL,
)
from app.core.config import Config
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.drive_file_share import DriveFileShare
from app.entity.persistent.file import FileEntity
from app.entity.persistent.file_encryption import FileEncryption
from app.entity.persistent.upload_task import UploadTask
from app.enum.drive_file_share_role import DriveFileShareRole
from app.enum.storage_type import StorageType
from app.enum.upload_task_status import UploadTaskStatus
from app.exception.errors import StorageAccessDeniedException
from app.scheduled_task.tasks import clean_up_stale_multipart_uploads_tasks
from app.schema.response.download_url import DownloadURL
from app.schema.response.multipart_upload import PartUrl
from app.service.storage.storage_service import StorageService
from app.service.upload_task_service import UploadTaskService
from app.utils.id import decode_id, encode_id
from test.api.routes.file.test_upload import UPLOAD_BASE, _auth
from test.utils import DEFAULT_CHUNK_SIZE, register_and_login

MULTIPART_BASE = f"{UPLOAD_BASE}/{FILE_UPLOAD_MULTIPART_URL}"
TASK_URL = f"{MULTIPART_BASE}/{FILE_UPLOAD_MULTIPART_TASK_URL}"
PART_URLS_URL = f"{MULTIPART_BASE}/{FILE_UPLOAD_MULTIPART_PART_URLS_URL}"
COMPLETE_URL = f"{MULTIPART_BASE}/{FILE_UPLOAD_MULTIPART_COMPLETE_URL}"
ABORT_URL = f"{MULTIPART_BASE}/{FILE_UPLOAD_MULTIPART_ABORT_URL}"
FILE_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FILE_URL}"
FOLDER_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FOLDER_URL}"
CALLBACK_URL_PATH = f"/{API_URL}/{V1_URL}/{CALLBACK_URL}"

HOST = "https://test-bucket.oss-cn-shanghai.aliyuncs.com"
GCM_TAG_BYTES = 16


def _fake_part_urls(object_key, upload_id, part_numbers):
    return [
        PartUrl(
            part_number=number,
            url=f"{HOST}/{object_key}?partNumber={number}&uploadId={upload_id}",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        for number in part_numbers
    ]


@pytest.fixture
def oss(monkeypatch):
    """桩掉 OSS 分片网络调用，返回可读写/可断言的调用记录。

    `parts` 由用例设置，作为 ListParts 的权威返回值（(part_number, etag, size) 列表）。
    """
    calls = {
        "initiate": [],
        "presign": [],
        "list_parts": [],
        "complete": [],
        "abort": [],
        "parts": [],
    }

    monkeypatch.setattr(StorageService, "build_host", lambda: HOST)
    monkeypatch.setattr(
        StorageService, "initiate_multipart_upload", lambda object_key: calls["initiate"].append(object_key) or "oss-upload-id"
    )
    monkeypatch.setattr(
        StorageService, "presign_upload_part",
        lambda object_key, upload_id, part_numbers: calls["presign"].append(list(part_numbers)) or _fake_part_urls(object_key, upload_id, part_numbers),
    )
    monkeypatch.setattr(
        StorageService, "list_parts", lambda object_key, upload_id: calls["list_parts"].append(upload_id) or calls["parts"]
    )
    monkeypatch.setattr(
        StorageService, "complete_multipart_upload",
        lambda object_key, upload_id, parts: calls["complete"].append((object_key, upload_id, list(parts))),
    )
    monkeypatch.setattr(
        StorageService, "abort_multipart_upload",
        lambda object_key, upload_id: calls["abort"].append((object_key, upload_id)),
    )
    return calls


def _create_task(test_client, token, *, file_size, file_name="secret.bin", file_hash="", parent_folder_id=None):
    return test_client.post(
        TASK_URL,
        headers=_auth(token),
        json={
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": file_name,
            "file_info": None,
            "parent_folder_id": parent_folder_id,
        },
    )


def _create_task_ok(test_client, token, *, file_size, file_hash="") -> dict:
    res = _create_task(test_client, token, file_size=file_size, file_hash=file_hash)
    assert res.status_code == status.HTTP_200_OK, res.json()
    return res.json()["data"]


def _task_id(data: dict) -> int:
    """响应里的 upload_id 是加密字符串，查库前必须还原为内部 int。"""
    return decode_id(data["upload_id"])


def _chunk_count(file_size: int) -> int:
    return (file_size + DEFAULT_CHUNK_SIZE - 1) // DEFAULT_CHUNK_SIZE


def _expected_part_sizes(file_size: int) -> list[tuple[int, str, int]]:
    """按加密布局生成权威分片列表：非末块 chunk_size+16，末块剩余明文+16。"""
    count = _chunk_count(file_size)
    sizes = []
    for index in range(count):
        start = index * DEFAULT_CHUNK_SIZE
        plain_len = min(DEFAULT_CHUNK_SIZE, file_size - start)
        sizes.append((index + 1, f"etag-{index + 1}", plain_len + GCM_TAG_BYTES))
    return sizes


class TestEncryptionGate:
    def test_disabled_by_config_returns_400(self, test_client, oss, monkeypatch):
        """Config.encryption.enabled=False 时不得创建加密任务（闸门）。"""
        monkeypatch.setattr(Config.encryption, "enabled", False)
        _, token = register_and_login(test_client)

        res = _create_task(test_client, token, file_size=1024)
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
        assert res.json()["success"] is False
        assert oss["initiate"] == []

    def test_requires_auth(self, test_client):
        res = test_client.post(
            TASK_URL,
            json={"file_hash": "", "file_size": 1024, "file_name": "a.bin", "file_info": None, "parent_folder_id": None},
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


class TestCreateMultipartTask:
    def test_returns_encryption_params_and_first_batch(self, test_client, oss):
        _, token = register_and_login(test_client)
        file_size = DEFAULT_CHUNK_SIZE + 100  # 2 块

        data = _create_task_ok(test_client, token, file_size=file_size)
        signature = data["signature"]
        multipart = signature["multipart"]

        assert isinstance(data["upload_id"], str)
        assert signature["strategy"] == "multipart"
        assert signature["method"] == "PUT"
        assert multipart["algorithm"] == Config.encryption.algorithm
        assert multipart["chunk_size"] == DEFAULT_CHUNK_SIZE
        assert multipart["chunk_count"] == 2
        assert multipart["plaintext_size"] == file_size
        assert multipart["ciphertext_size"] == file_size + GCM_TAG_BYTES * 2
        assert multipart["content_nonce"] and len(multipart["content_nonce"]) == 16
        # DEK 必须是 32 字节且 base64 可解
        assert len(base64.b64decode(multipart["key"])) == 32
        # 首批 URL 覆盖 1..next_part_number-1
        assert [part["part_number"] for part in multipart["part_urls"]] == list(
            range(1, multipart["next_part_number"])
        )
        assert multipart["next_part_number"] == min(
            multipart["part_url_batch_size"], multipart["chunk_count"]
        ) + 1
        assert oss["initiate"], "OSS InitiateMultipartUpload 未被调用"

    def test_dedup_is_inert_for_encrypted(self, test_client, db_session, oss):
        """加密任务默认跳过去重：即使同 hash 文件已存在也不得返回持有证明挑战。"""
        file_hash = "e" * 32
        db_session.add(
            FileEntity(
                original_name="existing.bin",
                storage_type=StorageType.OSS,
                size=1024,
                uri="bucket/existing.bin",
                hash=file_hash,
                created_at=datetime.now(timezone.utc),
            )
        )
        db_session.commit()

        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024, file_hash=file_hash)

        assert "challenge" not in data
        assert data["signature"]["strategy"] == "multipart"


class TestEncryptedDedupPrecedence:
    """加密上传永不参与秒传：两个开关的任意组合都必须走正常分片上传。

    总开关与加密去重开关的优先级本身由
    test/unit/test_config_encryption.py::TestInstantUploadPolicy 直接覆盖
    （服务层的加密回退会掩盖配置优先级，路由层观察不到差异）；这里验证的是
    用户可见行为：任何组合下都不得签发挑战、都必须发起 Multipart Upload。
    """

    def _seed_existing_file(self, db_session, file_hash, size=1024):
        db_session.add(
            FileEntity(
                original_name="existing.bin",
                storage_type=StorageType.OSS,
                size=size,
                uri="bucket/existing.bin",
                hash=file_hash,
                created_at=datetime.now(timezone.utc),
            )
        )
        db_session.commit()

    @pytest.mark.parametrize(
        ("instant_upload_enabled", "encrypted_dedup_enabled"),
        [(False, True), (True, True), (True, False), (False, False)],
    )
    def test_encrypted_upload_never_gets_challenge(
            self, test_client, db_session, oss, monkeypatch,
            instant_upload_enabled, encrypted_dedup_enabled,
    ):
        monkeypatch.setattr(
            Config.upload, "instant_upload_enabled", instant_upload_enabled
        )
        monkeypatch.setattr(
            Config.encryption, "dedup_enabled_for_encrypted", encrypted_dedup_enabled
        )
        file_hash = "e" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024, file_hash=file_hash)

        assert "challenge" not in data
        assert data["signature"]["strategy"] == "multipart"
        assert oss["initiate"], "加密上传必须发起 OSS Multipart Upload"


class TestIssuePartUrls:
    def test_issue_single_part(self, test_client, oss):
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=DEFAULT_CHUNK_SIZE * 3)
        upload_id = data["upload_id"]

        res = test_client.post(
            PART_URLS_URL, headers=_auth(token), json={"upload_id": upload_id, "part_numbers": [2]}
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        parts = res.json()["data"]["parts"]
        assert [part["part_number"] for part in parts] == [2]
        assert parts[0]["method"] == "PUT"
        assert parts[0]["url"].startswith(HOST)

    def test_cross_user_forbidden(self, test_client, oss):
        _, token_a = register_and_login(test_client)
        data = _create_task_ok(test_client, token_a, file_size=1024)

        _, token_b = register_and_login(test_client)
        res = test_client.post(
            PART_URLS_URL, headers=_auth(token_b), json={"upload_id": data["upload_id"], "part_numbers": [1]}
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()

    def test_raw_int_upload_id_rejected(self, test_client, oss):
        """upload_id 只接受加密字符串，裸 int 不得穿透到服务层。"""
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)

        res = test_client.post(
            PART_URLS_URL,
            headers=_auth(token),
            json={"upload_id": _task_id(data), "part_numbers": [1]},
        )
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT, res.json()
        assert res.json()["success"] is False

    def test_part_number_out_of_range(self, test_client, oss):
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=DEFAULT_CHUNK_SIZE)  # 1 块
        upload_id = data["upload_id"]

        for bad_number in (0, 2):
            res = test_client.post(
                PART_URLS_URL, headers=_auth(token), json={"upload_id": upload_id, "part_numbers": [bad_number]}
            )
            assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()

    def test_exceeding_batch_cap_rejected(self, test_client, oss):
        """超过 Config.encryption.max_part_url_batch_size 的批次必须被拒。"""
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)
        over = Config.encryption.max_part_url_batch_size + 1

        res = test_client.post(
            PART_URLS_URL,
            headers=_auth(token),
            json={"upload_id": data["upload_id"], "part_numbers": list(range(1, over + 1))},
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()

    def test_empty_or_oversized_payload_rejected(self, test_client, oss):
        """请求体层面的长度保护（项目把校验错误统一映射为 400）。"""
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)

        empty = test_client.post(
            PART_URLS_URL, headers=_auth(token), json={"upload_id": data["upload_id"], "part_numbers": []}
        )
        assert empty.status_code == status.HTTP_400_BAD_REQUEST, empty.json()

        too_many = test_client.post(
            PART_URLS_URL,
            headers=_auth(token),
            json={"upload_id": data["upload_id"], "part_numbers": list(range(1, 1002))},
        )
        assert too_many.status_code == status.HTTP_400_BAD_REQUEST, too_many.json()

    def test_expired_task_rejected(self, test_client, db_session, oss):
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)

        task = db_session.get(UploadTask, _task_id(data))
        task.expired_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db_session.add(task)
        db_session.commit()

        res = test_client.post(
            PART_URLS_URL, headers=_auth(token), json={"upload_id": data["upload_id"], "part_numbers": [1]}
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()


class TestCompleteMultipartUpload:
    def test_part_size_mismatch_rejected_without_persisting(self, test_client, db_session, oss):
        """分片大小不符（以 OSS ListParts 为准）必须 400 且不落地任何文件。"""
        _, token = register_and_login(test_client)
        file_size = DEFAULT_CHUNK_SIZE + 100
        data = _create_task_ok(test_client, token, file_size=file_size)

        # 第一块少了 tag 长度
        oss["parts"] = [(1, "etag-1", DEFAULT_CHUNK_SIZE), (2, "etag-2", 116)]

        res = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
        assert oss["complete"] == []

        db_session.expire_all()
        object_key = data["signature"]["object_key"]
        assert db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).first() is None
        assert db_session.get(UploadTask, _task_id(data)).status == UploadTaskStatus.PENDING

    def test_missing_part_rejected(self, test_client, db_session, oss):
        _, token = register_and_login(test_client)
        file_size = DEFAULT_CHUNK_SIZE + 100
        data = _create_task_ok(test_client, token, file_size=file_size)

        oss["parts"] = [(1, "etag-1", DEFAULT_CHUNK_SIZE + GCM_TAG_BYTES)]  # 缺第 2 块

        res = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
        assert oss["complete"] == []

    def test_complete_success_persists_encrypted_file(self, test_client, db_session, oss):
        user_name, token = register_and_login(test_client)
        file_size = DEFAULT_CHUNK_SIZE + 100
        data = _create_task_ok(test_client, token, file_size=file_size)
        object_key = data["signature"]["object_key"]
        oss["parts"] = _expected_part_sizes(file_size)

        res = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_200_OK, res.json()
        payload = res.json()["data"]
        assert isinstance(payload["file_id"], int)
        assert payload["instant"] is False

        # 用 OSS 权威 etag 完成合并，客户端不上报分片信息
        assert oss["complete"] == [(object_key, "oss-upload-id", [(1, "etag-1"), (2, "etag-2")])]

        db_session.expire_all()
        file_entity = db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).first()
        assert file_entity is not None
        assert file_entity.hash is None, "加密文件不得写入明文 hash（否则可能命中秒传去重）"
        assert file_entity.size == file_size

        encryption = db_session.exec(
            select(FileEncryption).where(FileEncryption.file_id == file_entity.id)
        ).first()
        assert encryption is not None
        assert encryption.algorithm == Config.encryption.algorithm
        assert encryption.wrapping_scheme == "server_master_v1"
        assert encryption.chunk_count == 2
        assert encryption.ciphertext_size == file_size + GCM_TAG_BYTES * 2
        assert len(encryption.content_nonce) == 16
        # 落库的 DEK 是包裹后的密文，不等于任务上下文中的明文
        assert encryption.wrapped_key.startswith("gAAAAA")

        drive_file = db_session.exec(select(DriveFile).where(DriveFile.file_id == file_entity.id)).first()
        assert drive_file is not None
        share = db_session.exec(
            select(DriveFileShare).where(DriveFileShare.drive_file_id == drive_file.id)
        ).first()
        assert share is not None and share.role == DriveFileShareRole.OWNER

        assert db_session.get(UploadTask, _task_id(data)).status == UploadTaskStatus.COMPLETED

    def test_complete_is_idempotent(self, test_client, db_session, oss):
        _, token = register_and_login(test_client)
        file_size = 1024
        data = _create_task_ok(test_client, token, file_size=file_size)
        oss["parts"] = _expected_part_sizes(file_size)

        first = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert first.status_code == status.HTTP_200_OK, first.json()
        file_id = first.json()["data"]["file_id"]

        second = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert second.status_code == status.HTTP_200_OK, second.json()
        assert second.json()["data"]["file_id"] is None

        db_session.expire_all()
        object_key = data["signature"]["object_key"]
        rows = db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).all()
        assert len(rows) == 1
        assert rows[0].id == file_id

    def test_cross_user_forbidden(self, test_client, oss):
        _, token_a = register_and_login(test_client)
        data = _create_task_ok(test_client, token_a, file_size=1024)

        _, token_b = register_and_login(test_client)
        res = test_client.post(COMPLETE_URL, headers=_auth(token_b), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()

    def test_oss_access_denied_returns_clear_business_error(self, test_client, monkeypatch, oss):
        """OSS 403 必须转成明确的业务异常（503），而不是未处理的 500。"""
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)

        def _denied(object_key, upload_id):
            raise StorageAccessDeniedException(
                operation="ListParts",
                detail="OSS ListParts returned 403 AccessDenied (request_id=req-1)",
            )

        monkeypatch.setattr(StorageService, "list_parts", _denied)

        res = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_503_SERVICE_UNAVAILABLE, res.json()
        body = res.json()
        assert body["success"] is False
        assert body["message"] == STORAGE_ACCESS_DENIED_EXCEPTION_MESSAGE
        assert "ListParts" in body["detail"]

    def test_plaintext_task_not_completable(self, test_client, db_session, monkeypatch, oss):
        """明文任务没有 multipart 上下文，不能走 complete 接口落地。"""
        from test.api.routes.file.test_upload import _fake_signature

        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/task",
            headers=_auth(token),
            json={
                "file_hash": "f9" * 16,
                "file_size": 1024,
                "file_name": "plain.bin",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        upload_id = res.json()["data"]["upload_id"]

        complete = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": upload_id})
        assert complete.status_code == status.HTTP_403_FORBIDDEN, complete.json()


class TestAbortMultipartUpload:
    def test_abort_marks_task_failed(self, test_client, db_session, oss):
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)

        res = test_client.post(ABORT_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["data"]["aborted"] is True
        assert len(oss["abort"]) == 1

        db_session.expire_all()
        assert db_session.get(UploadTask, _task_id(data)).status == UploadTaskStatus.FAILED

    def test_abort_after_complete_is_noop(self, test_client, oss):
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)
        oss["parts"] = _expected_part_sizes(1024)
        assert test_client.post(
            COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]}
        ).status_code == status.HTTP_200_OK

        res = test_client.post(ABORT_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert oss["abort"] == [], "已完成的任务不得再中止 OSS 分片"

    def test_cross_user_forbidden(self, test_client, oss):
        _, token_a = register_and_login(test_client)
        data = _create_task_ok(test_client, token_a, file_size=1024)

        _, token_b = register_and_login(test_client)
        res = test_client.post(ABORT_URL, headers=_auth(token_b), json={"upload_id": data["upload_id"]})
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()


class TestStaleMultipartCleanup:
    """超时未完成的分片上传清理：只有 OSS abort 成功才允许把任务置为 expired。"""

    def _make_expired_task(self, test_client, db_session, token) -> int:
        data = _create_task_ok(test_client, token, file_size=1024)
        task = db_session.get(UploadTask, _task_id(data))
        task.expired_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db_session.add(task)
        db_session.commit()
        return _task_id(data)

    def test_aborts_oss_and_marks_expired(self, test_client, db_session, monkeypatch, oss):
        def _record_abort(object_key, upload_id):
            oss["abort"].append((object_key, upload_id))

        monkeypatch.setattr(StorageService, "abort_multipart_upload", _record_abort)
        _, token = register_and_login(test_client)
        task_id = self._make_expired_task(test_client, db_session, token)
        expected_upload_id = (db_session.get(UploadTask, task_id).context or {})["multipart"]["oss_upload_id"]

        asyncio.run(clean_up_stale_multipart_uploads_tasks())

        aborted_upload_ids = [upload_id for _, upload_id in oss["abort"]]
        assert expected_upload_id in aborted_upload_ids, "过期分片上传必须调用 OSS abort 回收残片"
        db_session.expire_all()
        assert db_session.get(UploadTask, task_id).status == UploadTaskStatus.EXPIRED

    def test_abort_failure_keeps_task_pending_for_retry(self, test_client, db_session, monkeypatch, oss):
        """OSS abort 失败时不得把任务标为 expired，否则孤儿分片永远不会被重试回收。"""
        _, token = register_and_login(test_client)
        task_id = self._make_expired_task(test_client, db_session, token)

        def _abort_fails(object_key, upload_id):
            raise RuntimeError("oss unavailable")

        monkeypatch.setattr(StorageService, "abort_multipart_upload", _abort_fails)

        asyncio.run(clean_up_stale_multipart_uploads_tasks())

        db_session.expire_all()
        task = db_session.get(UploadTask, task_id)
        assert task.status == UploadTaskStatus.PENDING, "abort 失败必须保留 PENDING 以便下一轮重试"
        assert task_id in [
            expired.id for expired in UploadTaskService(db_session).list_expired_pending_multipart()
        ], "下一轮清理必须仍能捞到该任务"


class TestCallbackGuard:
    def test_form_callback_ignored_for_encrypted_task(self, test_client, db_session, monkeypatch, oss):
        """OSS 表单回调不适用于分片上传，不得落地加密任务。"""

        async def _noop(request):
            return None

        monkeypatch.setattr(StorageService, "verify_callback", _noop)

        _, token = register_and_login(test_client)
        file_size = 2048
        data = _create_task_ok(test_client, token, file_size=file_size)
        object_key = data["signature"]["object_key"]

        res = test_client.post(CALLBACK_URL_PATH, data={"object": object_key, "size": str(file_size)})
        assert res.status_code == status.HTTP_200_OK, res.json()

        db_session.expire_all()
        assert db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).first() is None
        assert db_session.get(UploadTask, _task_id(data)).status == UploadTaskStatus.PENDING


class TestDownloadEncryptionMetadata:
    def test_download_url_carries_decryption_params(self, test_client, db_session, monkeypatch, oss):
        user_name, token = register_and_login(test_client)
        file_size = 1024
        data = _create_task_ok(test_client, token, file_size=file_size)
        oss["parts"] = _expected_part_sizes(file_size)
        complete = test_client.post(COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]})
        assert complete.status_code == status.HTTP_200_OK, complete.json()

        monkeypatch.setattr(
            StorageService, "get_download_url_for_uri",
            lambda uri, source=None: DownloadURL(
                url="https://x.oss.example/object",
                method="GET",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            ),
        )

        db_session.expire_all()
        object_key = data["signature"]["object_key"]
        file_entity = db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).first()
        drive_file = db_session.exec(select(DriveFile).where(DriveFile.file_id == file_entity.id)).first()

        res = test_client.get(
            f"{FILE_BASE}/{GET_DOWNLOAD_URL}",
            headers=_auth(token),
            params={"file_id": encode_id(drive_file.id)},
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        encryption = res.json()["data"]["encryption"]
        assert encryption is not None
        assert encryption["algorithm"] == Config.encryption.algorithm
        assert encryption["chunk_count"] == 1
        assert encryption["plaintext_size"] == file_size
        assert encryption["ciphertext_size"] == file_size + GCM_TAG_BYTES
        # 返回的必须是可取用的明文 DEK（有读权限即可解密）
        assert len(base64.b64decode(encryption["key"])) == 32

    def test_plaintext_download_has_no_encryption_block(self, test_client, db_session, monkeypatch):
        from test.api.routes.file.test_file import _seed_drive_file, _user_id

        monkeypatch.setattr(
            StorageService, "get_download_url_for_uri",
            lambda uri, source=None: DownloadURL(
                url="https://x.oss.example/object",
                method="GET",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            ),
        )
        user_name, token = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name))

        res = test_client.get(
            f"{FILE_BASE}/{GET_DOWNLOAD_URL}", headers=_auth(token), params={"file_id": file_id}
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["data"]["encryption"] is None


class TestEncryptedFileListing:
    """回归：加密文件 hash 为 NULL，目录列表必须照常返回（曾经 500）。"""

    def test_encrypted_file_appears_in_directory_listing(self, test_client, db_session, oss):
        _, token = register_and_login(test_client)
        file_size = 1024
        data = _create_task_ok(test_client, token, file_size=file_size)
        oss["parts"] = _expected_part_sizes(file_size)
        assert test_client.post(
            COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]}
        ).status_code == status.HTTP_200_OK

        db_session.expire_all()
        res = test_client.get(f"{FOLDER_BASE}/home/items", headers=_auth(token))

        assert res.status_code == status.HTTP_200_OK, res.json()
        file_list = res.json()["data"]["file_list"]
        assert len(file_list) == 1, f"加密文件必须出现在目录列表中: {file_list}"
        assert file_list[0]["file_name"] == "secret.bin"
        assert file_list[0]["file_hash"] is None, "加密文件对外的 hash 为空"

    def test_encrypted_file_metadata_endpoint(self, test_client, db_session, oss):
        """GET /drive/file/get-data 同样不得因 hash 为 NULL 而报错（该响应不含 hash 字段）。"""
        _, token = register_and_login(test_client)
        data = _create_task_ok(test_client, token, file_size=1024)
        oss["parts"] = _expected_part_sizes(1024)
        assert test_client.post(
            COMPLETE_URL, headers=_auth(token), json={"upload_id": data["upload_id"]}
        ).status_code == status.HTTP_200_OK

        db_session.expire_all()
        object_key = data["signature"]["object_key"]
        file_entity = db_session.exec(select(FileEntity).where(FileEntity.uri.endswith(object_key))).first()
        drive_file = db_session.exec(select(DriveFile).where(DriveFile.file_id == file_entity.id)).first()

        res = test_client.get(
            f"{FILE_BASE}/{GET_FILE_DATA_URL}",
            headers=_auth(token),
            params={"file_id": encode_id(drive_file.id)},
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["data"]["file_name"] == "secret.bin"
