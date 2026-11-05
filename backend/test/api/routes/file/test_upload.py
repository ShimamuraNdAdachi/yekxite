import hashlib
from datetime import datetime, timezone, timedelta

import pytest
from fastapi import status

from app.constant.url import (
    API_URL,
    V1_URL,
    DRIVE_URL,
    FILE_URL,
    FILE_UPLOAD_URL,
    FILE_UPLOAD_CONFIG_URL,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
    FILE_UPLOAD_PROOF_URL,
)
from app.core.config import Config
from app.schema.response.upload_signature import UploadSignature
from app.service.storage.storage_service import StorageService
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType
from app.utils.id import decode_id
from test.utils import register_and_login

UPLOAD_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FILE_URL}/{FILE_UPLOAD_URL}"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _fake_signature(object_key):
    return UploadSignature(
        upload_url="https://test-bucket.oss-cn-shanghai.aliyuncs.com",
        method="POST",
        object_key=object_key,
        expire_at=datetime.now(timezone.utc) + timedelta(hours=1),
        strategy="form",
        form_data={"policy": "fake-policy"},
    )


def _fake_range_bytes(uri, offset, length):
    # 秒传持有证明抽样：返回固定长度字节，配合测试端重算 expected_hash
    return b"X" * length


def _compute_proof_hash(challenge_token: str, length: int) -> str:
    return hashlib.sha256(challenge_token.encode("utf-8") + b"X" * length).hexdigest()


class TestUploadConfig:
    def test_get_config(self, test_client):
        res = test_client.get(f"{UPLOAD_BASE}/{FILE_UPLOAD_CONFIG_URL}")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["chunk_size"] > 0
        assert data["max_file_size"] > 0
        assert data["max_chunks"] > 0
        assert data["instant_upload_enabled"] is True


class TestCreateUploadTask:
    def test_create_task_success(self, test_client, monkeypatch):
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        _, token = register_and_login(test_client)

        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": "d41d8cd98f00b204e9800998ecf8427e",
                "file_size": 1024,
                "file_name": "test.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert isinstance(data["upload_id"], str)
        assert decode_id(data["upload_id"]) is not None
        assert data["signature"]["object_key"]

    def test_create_task_invalid_filename(self, test_client, monkeypatch):
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        _, token = register_and_login(test_client)

        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": "d41d8cd98f00b204e9800998ecf8427e",
                "file_size": 1024,
                "file_name": "bad/name.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.json()["success"] is False

    def test_create_task_zero_size(self, test_client, monkeypatch):
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        _, token = register_and_login(test_client)

        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": "d41d8cd98f00b204e9800998ecf8427e",
                "file_size": 0,
                "file_name": "test.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_task_requires_auth(self, test_client):
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            json={
                "file_hash": "d41d8cd98f00b204e9800998ecf8427e",
                "file_size": 1024,
                "file_name": "test.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


class TestInstantUpload:
    def _seed_existing_file(self, db_session, file_hash, size=100):
        db_session.add(
            FileEntity(
                original_name="existing.txt",
                storage_type=StorageType.OSS,
                size=size,
                uri="bucket/existing.txt",
                hash=file_hash,
                created_at=datetime.now(timezone.utc),
            )
        )
        db_session.commit()

    def test_instant_upload_returns_challenge_when_hash_exists(
            self, test_client, db_session, monkeypatch
    ):
        """秒传命中不再直接绑定，而是返回持有证明挑战。"""
        monkeypatch.setattr(StorageService, "read_object_range_for_uri", _fake_range_bytes)
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 100,
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert "challenge" in data
        assert "instant" not in data
        challenge = data["challenge"]
        assert challenge["algorithm"] == "sha256"
        assert challenge["length"] == 100

    def test_global_switch_off_falls_back_to_normal_upload(
            self, test_client, db_session, monkeypatch
    ):
        """秒传总开关关闭时，即使哈希与大小均命中也不返回挑战。"""
        monkeypatch.setattr(Config.upload, "instant_upload_enabled", False)
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        monkeypatch.setattr(
            StorageService,
            "read_object_range_for_uri",
            lambda *args: pytest.fail("dedup disabled: OSS range read must not happen"),
        )
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 100,
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert "challenge" not in data
        assert "upload_id" in data
        assert data["signature"]["object_key"]

    def test_global_switch_off_rejects_proof(
            self, test_client, db_session, monkeypatch
    ):
        """总开关关闭后，历史挑战也不得再完成秒传绑定。"""
        monkeypatch.setattr(StorageService, "read_object_range_for_uri", _fake_range_bytes)
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        reg_res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 100,
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        challenge = reg_res.json()["data"]["challenge"]
        proof_hash = _compute_proof_hash(challenge["challenge_token"], challenge["length"])

        monkeypatch.setattr(Config.upload, "instant_upload_enabled", False)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_PROOF_URL}",
            headers=_auth(token),
            json={"challenge_token": challenge["challenge_token"], "proof_hash": proof_hash},
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
        assert res.json()["success"] is False

    def test_empty_hash_never_hits_dedup(
            self, test_client, db_session, monkeypatch
    ):
        """空哈希不做内容寻址：历史 hash='' 行不得成为“公共哈希”。"""
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        self._seed_existing_file(db_session, "", size=100)

        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": "",
                "file_size": 100,
                "file_name": "legacy.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert "challenge" not in data
        assert "upload_id" in data
        assert data["signature"]["object_key"]

    def test_instant_upload_size_mismatch_falls_back_to_normal(
            self, test_client, db_session, monkeypatch
    ):
        """哈希命中但 size 不匹配视为探测，回退普通上传（不回显是否存在）。"""
        monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash, size=100)

        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 999,  # 与已存在文件 size 不一致
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert "challenge" not in data
        assert "upload_id" in data
        assert data["signature"]["object_key"]

    def test_complete_instant_upload_success(self, test_client, db_session, monkeypatch):
        """持有证明校验通过后完成绑定。"""
        monkeypatch.setattr(StorageService, "read_object_range_for_uri", _fake_range_bytes)
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        reg_res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 100,
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        challenge = reg_res.json()["data"]["challenge"]
        proof_hash = _compute_proof_hash(challenge["challenge_token"], challenge["length"])

        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_PROOF_URL}",
            headers=_auth(token),
            json={"challenge_token": challenge["challenge_token"], "proof_hash": proof_hash},
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["data"]["instant"] is True

    def test_complete_instant_upload_wrong_proof_rejected(
            self, test_client, db_session, monkeypatch
    ):
        """持有证明错误（如仅凭哈希猜内容）应被拒绝。"""
        monkeypatch.setattr(StorageService, "read_object_range_for_uri", _fake_range_bytes)
        file_hash = "a" * 32
        self._seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        reg_res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": file_hash,
                "file_size": 100,
                "file_name": "existing.txt",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        challenge = reg_res.json()["data"]["challenge"]

        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_PROOF_URL}",
            headers=_auth(token),
            json={"challenge_token": challenge["challenge_token"], "proof_hash": "0" * 64},
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert res.json()["success"] is False
