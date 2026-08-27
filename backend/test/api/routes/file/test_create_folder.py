from fastapi import status

from app.constant.url import (
    API_URL,
    V1_URL,
    DRIVE_URL,
    FOLDER_URL,
    CREATE_FOLDER_URL,
    GET_FOLDER_DATA_URL,
    DELETE_FOLDER_URL,
)
from test.utils import register_and_login

FOLDER_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FOLDER_URL}"
ROOT_FOLDER = "home"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _create_folder(client, token, folder_name, parent_id=None):
    res = client.post(
        f"{FOLDER_BASE}/{CREATE_FOLDER_URL}",
        headers=_auth(token),
        json={"folder_name": folder_name, "parent_id": parent_id},
    )
    assert res.status_code == status.HTTP_200_OK, res.json()
    return res.json()["data"]


class TestCreateFolder:
    def test_create_root_folder(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_folder(test_client, token, "folder_test")
        assert isinstance(data["id"], str)
        assert data["name"] == "folder_test"
        assert data["parent_id"] is None

    def test_create_subfolder(self, test_client):
        _, token = register_and_login(test_client)
        parent = _create_folder(test_client, token, "parent")
        child = _create_folder(test_client, token, "child", parent_id=parent["id"])
        assert child["parent_id"] == parent["id"]

    def test_create_folder_invalid_name(self, test_client):
        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{FOLDER_BASE}/{CREATE_FOLDER_URL}",
            headers=_auth(token),
            json={"folder_name": "bad/name", "parent_id": None},
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.json()["success"] is False

    def test_create_folder_requires_auth(self, test_client):
        res = test_client.post(
            f"{FOLDER_BASE}/{CREATE_FOLDER_URL}",
            json={"folder_name": "x", "parent_id": None},
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


class TestListFolderItems:
    def test_root_items_contains_created_folder(self, test_client):
        _, token = register_and_login(test_client)
        _create_folder(test_client, token, "listed_folder")

        res = test_client.get(f"{FOLDER_BASE}/{ROOT_FOLDER}/items", headers=_auth(token))
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        folder_names = [f["name"] for f in data["folder_list"]]
        assert "listed_folder" in folder_names

    def test_child_items(self, test_client):
        _, token = register_and_login(test_client)
        parent = _create_folder(test_client, token, "parent")
        _create_folder(test_client, token, "child", parent_id=parent["id"])

        res = test_client.get(f"{FOLDER_BASE}/{parent['id']}/items", headers=_auth(token))
        assert res.status_code == status.HTTP_200_OK
        folder_names = [f["name"] for f in res.json()["data"]["folder_list"]]
        assert "child" in folder_names


class TestGetFolderData:
    def test_get_folder_data(self, test_client):
        _, token = register_and_login(test_client)
        folder = _create_folder(test_client, token, "data_folder")

        res = test_client.get(f"{FOLDER_BASE}/{GET_FOLDER_DATA_URL}", headers=_auth(token), params={"folder_id": folder["id"]})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"]["name"] == "data_folder"

    def test_get_other_user_folder_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        folder = _create_folder(test_client, token_a, "a_folder")

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FOLDER_BASE}/{GET_FOLDER_DATA_URL}", headers=_auth(token_b), params={"folder_id": folder["id"]})
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestDeleteFolder:
    def test_delete_folder(self, test_client):
        _, token = register_and_login(test_client)
        folder = _create_folder(test_client, token, "to_delete")

        res = test_client.get(f"{FOLDER_BASE}/{DELETE_FOLDER_URL}", headers=_auth(token), params={"folder_id": folder["id"]})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["success"] is True

    def test_delete_other_user_folder_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        folder = _create_folder(test_client, token_a, "a_folder")

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FOLDER_BASE}/{DELETE_FOLDER_URL}", headers=_auth(token_b), params={"folder_id": folder["id"]})
        assert res.status_code == status.HTTP_403_FORBIDDEN
