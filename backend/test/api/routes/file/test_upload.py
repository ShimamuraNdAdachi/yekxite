from datetime import datetime, timezone, timedelta

from fastapi import status

from app.constant.url import (
    API_URL,
    V1_URL,
    DRIVE_URL,
    FILE_URL,
    FILE_UPLOAD_URL,
    FILE_UPLOAD_CONFIG_URL,
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
)
from app.schema.response.upload_signature import UploadSignature
from app.service.storage.storage_service import StorageService
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType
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


class TestUploadConfig:
    def test_get_config(self, test_client):
        res = test_client.get(f"{UPLOAD_BASE}/{FILE_UPLOAD_CONFIG_URL}")
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["chunk_size"] > 0
        assert data["max_file_size"] > 0
        assert data["max_chunks"] > 0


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
        assert isinstance(data["upload_id"], int)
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
    def test_instant_upload_when_hash_exists(self, test_client, db_session):
        file_hash = "a" * 32
        db_session.add(
            FileEntity(
                original_name="existing.txt",
                storage_type=StorageType.OSS,
                size=100,
                uri="bucket/existing.txt",
                hash=file_hash,
                created_at=datetime.now(timezone.utc),
            )
        )
        db_session.commit()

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
        assert res.json()["data"]["instant"] is True
