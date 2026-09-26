"""上传任务的授权与大小边界测试。

register_upload_task 在注册前会做两件事，此前都没有测试：
- 通过场景处理器校验目标文件夹归属（云盘场景）
- 校验 file_size 落在 (0, MAX_FILE_SIZE]
"""
import pytest
from fastapi import status

from app.constant.url import (
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
)
from app.core.config import Config
from app.service.storage.storage_service import StorageService
from test.api.routes.file.test_upload import (
    UPLOAD_BASE,
    _auth,
    _fake_signature,
)
from test.api.routes.file.test_create_folder import FOLDER_BASE, _create_folder
from test.utils import register_and_login

MAX_FILE_SIZE = Config.local_storage.chunk.default_max_file_size


@pytest.fixture(autouse=True)
def _stub_signature(monkeypatch):
    monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)


def _create_task(test_client, token, *, file_size=1024, parent_folder_id=None, file_hash="aa" * 16):
    return test_client.post(
        f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
        headers=_auth(token),
        json={
            "file_hash": file_hash,
            "file_size": file_size,
            "file_name": "auth.bin",
            "file_info": None,
            "parent_folder_id": parent_folder_id,
        },
    )


class TestParentFolderAuthorization:
    def test_cannot_upload_into_another_users_folder(self, test_client):
        """把文件传进他人文件夹必须 403。"""
        _, victim_token = register_and_login(test_client)
        victim_folder = _create_folder(test_client, victim_token, "victim-folder")

        _, intruder_token = register_and_login(test_client)
        res = _create_task(test_client, intruder_token, parent_folder_id=victim_folder["id"])

        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()

    def test_can_upload_into_own_folder(self, test_client):
        _, token = register_and_login(test_client)
        folder = _create_folder(test_client, token, "my-folder")

        res = _create_task(test_client, token, parent_folder_id=folder["id"])
        assert res.status_code == status.HTTP_200_OK, res.json()

    def test_upload_into_nonexistent_folder_rejected(self, test_client):
        _, token = register_and_login(test_client)
        res = _create_task(test_client, token, parent_folder_id="Kk7jmxO4")
        assert res.status_code in (
            status.HTTP_403_FORBIDDEN,
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        ), res.json()


class TestFileSizeBoundaries:
    @pytest.mark.parametrize("file_size", [0, -1, MAX_FILE_SIZE + 1])
    def test_out_of_range_sizes_rejected(self, test_client, file_size):
        _, token = register_and_login(test_client)
        res = _create_task(test_client, token, file_size=file_size)
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()

    def test_max_size_is_accepted(self, test_client):
        _, token = register_and_login(test_client)
        res = _create_task(test_client, token, file_size=MAX_FILE_SIZE)
        assert res.status_code == status.HTTP_200_OK, res.json()

    def test_min_size_is_accepted(self, test_client):
        _, token = register_and_login(test_client)
        res = _create_task(test_client, token, file_size=1)
        assert res.status_code == status.HTTP_200_OK, res.json()


class TestFilenameValidation:
    @pytest.mark.parametrize("file_name", ["", "bad/name.txt", "a" * 300, "CON"])
    def test_invalid_filenames_rejected(self, test_client, file_name):
        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": "bb" * 16,
                "file_size": 10,
                "file_name": file_name,
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST, res.json()
