from datetime import datetime, timezone, timedelta

from fastapi import status
from sqlmodel import select

from app.constant.url import (
    API_URL,
    V1_URL,
    DRIVE_URL,
    FILE_URL,
    GET_FILE_DATA_URL,
    DELETE_FILE_URL,
    GET_DOWNLOAD_URL,
)
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType
from app.entity.persistent.drive_file import DriveFile
from app.entity.persistent.drive_file_share import DriveFileShare
from app.entity.persistent.user import User
from app.enum.drive_file_share_role import DriveFileShareRole
from app.utils.id import encode_id
from app.schema.response.download_url import DownloadURL
from app.service.storage.storage_service import StorageService
from test.utils import register_and_login

FILE_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FILE_URL}"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _user_id(db_session, user_name):
    return db_session.exec(select(User).where(User.user_name == user_name)).first().id


def _seed_drive_file(db_session, user_id):
    """构造一个属于指定用户的云盘文件，返回加密后的 drive_file id。"""
    file_entity = FileEntity(
        original_name="drive.txt",
        storage_type=StorageType.OSS,
        size=2048,
        uri="bucket/drive.txt",
        hash="b" * 32,
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(file_entity)
    db_session.flush()

    drive_file = DriveFile(
        file_id=file_entity.id,
        folder_id=None,
        is_deleted=False,
        created_at=datetime.now(timezone.utc),
        updated_at=None,
    )
    db_session.add(drive_file)
    db_session.flush()

    db_session.add(
        DriveFileShare(
            drive_file_id=drive_file.id,
            user_id=user_id,
            role=DriveFileShareRole.OWNER,
        )
    )
    db_session.commit()

    return encode_id(drive_file.id)


class TestGetFileData:
    def test_get_file_data(self, test_client, db_session):
        user_name, token = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name))

        res = test_client.get(f"{FILE_BASE}/{GET_FILE_DATA_URL}", headers=_auth(token), params={"file_id": file_id})
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert data["file_name"] == "drive.txt"
        assert data["file_size"] == 2048

    def test_get_other_user_file_forbidden(self, test_client, db_session):
        user_name_a, _ = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name_a))

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FILE_BASE}/{GET_FILE_DATA_URL}", headers=_auth(token_b), params={"file_id": file_id})
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestDeleteFile:
    def test_delete_file(self, test_client, db_session):
        user_name, token = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name))

        res = test_client.get(f"{FILE_BASE}/{DELETE_FILE_URL}", headers=_auth(token), params={"file_id": file_id})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["success"] is True

    def test_delete_other_user_file_forbidden(self, test_client, db_session):
        user_name_a, _ = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name_a))

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FILE_BASE}/{DELETE_FILE_URL}", headers=_auth(token_b), params={"file_id": file_id})
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestDownloadUrl:
    def test_download_url_success(self, test_client, db_session, monkeypatch):
        captured = {}

        def fake_download_url(object_key, source=None):
            captured["object_key"] = object_key
            captured["source"] = source
            return DownloadURL(
                url=f"https://{source}.oss.example/object",
                method="GET",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )

        monkeypatch.setattr(StorageService, "get_download_url", fake_download_url)

        user_name, token = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name))

        res = test_client.get(f"{FILE_BASE}/{GET_DOWNLOAD_URL}", headers=_auth(token), params={"file_id": file_id})
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert data["method"] == "GET"
        assert data["url"]
        assert data["expires_at"]
        # bucket 应从数据库 uri（bucket/drive.txt）中解析
        assert captured["source"] == "bucket"
        assert captured["object_key"] == "drive.txt"

    def test_download_other_user_forbidden(self, test_client, db_session, monkeypatch):
        monkeypatch.setattr(
            StorageService,
            "get_download_url",
            lambda object_key, source=None: DownloadURL(
                url="https://x.oss.example/object",
                method="GET",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            ),
        )
        user_name_a, _ = register_and_login(test_client)
        file_id = _seed_drive_file(db_session, _user_id(db_session, user_name_a))

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FILE_BASE}/{GET_DOWNLOAD_URL}", headers=_auth(token_b), params={"file_id": file_id})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_download_requires_auth(self, test_client):
        res = test_client.get(f"{FILE_BASE}/{GET_DOWNLOAD_URL}", params={"file_id": "whatever"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
