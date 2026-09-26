import pytest
from fastapi import status
from sqlalchemy import text
from sqlmodel import select

from app.constant.url import (
    API_URL,
    V1_URL,
    DRIVE_URL,
    FOLDER_URL,
    CREATE_FOLDER_URL,
    GET_FOLDER_DATA_URL,
    DELETE_FOLDER_URL,
)
from app.entity.persistent.folder import Folder
from app.entity.persistent.user import User
from app.exception.errors import FolderNotBelongsToUserException
from app.service.folder_service import FolderService
from app.utils.id import decode_id
from test.utils import register_and_login

FOLDER_BASE = f"/{API_URL}/{V1_URL}/{DRIVE_URL}/{FOLDER_URL}"
ROOT_FOLDER = "home"

# 全部用例共享同一个 test.db：用一个远离真实自增区的 id 表示"不存在的祖先"，
# 避免与其它用例创建的文件夹真实 id 撞号（撞号会变成真实的越权校验失败，而非缺失祖先）
MISSING_FOLDER_ID = 2_000_000_000


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _user_id(db_session, user_name):
    return db_session.exec(select(User).where(User.user_name == user_name)).first().id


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

        # 断言副作用：删除后该文件夹不再出现在根目录列表里
        listing = test_client.get(f"{FOLDER_BASE}/{ROOT_FOLDER}/items", headers=_auth(token))
        names = [item["name"] for item in listing.json()["data"]["folder_list"]]
        assert "to_delete" not in names

    def test_delete_other_user_folder_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        folder = _create_folder(test_client, token_a, "a_folder")

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{FOLDER_BASE}/{DELETE_FOLDER_URL}", headers=_auth(token_b), params={"folder_id": folder["id"]})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_deleted_folder_items_forbidden(self, test_client):
        """软删除后不应再有归属：check_folder_belongs_to_user 曾缺少 is_deleted 过滤。"""
        _, token = register_and_login(test_client)
        folder = _create_folder(test_client, token, "gone")

        assert test_client.get(f"{FOLDER_BASE}/{DELETE_FOLDER_URL}", headers=_auth(token),
                               params={"folder_id": folder["id"]}).status_code == status.HTTP_200_OK

        items = test_client.get(f"{FOLDER_BASE}/{folder['id']}/items", headers=_auth(token))
        assert items.status_code == status.HTTP_403_FORBIDDEN


class TestFolderBreadcrumbs:
    """面包屑接口直接接收客户端传入的 folder_id，必须做归属校验。"""

    def _build_nested(self, test_client, token):
        home = _create_folder(test_client, token, "L1")
        second = _create_folder(test_client, token, "L2", parent_id=home["id"])
        third = _create_folder(test_client, token, "L3", parent_id=second["id"])
        return home, second, third

    def test_breadcrumbs_are_top_down(self, test_client):
        _, token = register_and_login(test_client)
        _, _, third = self._build_nested(test_client, token)

        res = test_client.get(f"{FOLDER_BASE}/{third['id']}/items", headers=_auth(token))
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert [b["name"] for b in res.json()["data"]["breadcrumbs"]] == ["L1", "L2", "L3"]

    def test_other_user_cannot_traverse_folder_ancestry(self, test_client, db_session):
        """跨用户请求不得泄漏他人文件夹名，也不得 500。"""
        _, owner_token = register_and_login(test_client)
        _, _, third = self._build_nested(test_client, owner_token)

        intruder_name, intruder_token = register_and_login(test_client)
        res = test_client.get(f"{FOLDER_BASE}/{third['id']}/items", headers=_auth(intruder_token))
        assert res.status_code == status.HTTP_403_FORBIDDEN

        # 直接调用服务层，确保面包屑自身拒绝跨用户读取，而不是只靠列表接口兜住
        with pytest.raises(FolderNotBelongsToUserException):
            FolderService(db_session).get_folder_path_breadcrumbs(
                user_id=_user_id(db_session, intruder_name),
                folder_id=decode_id(third["id"]),
            )

    def test_breadcrumbs_skip_missing_ancestor(self, test_client, db_session):
        """祖先链断裂（parent 指向不存在的 id）应安全截断，而不是 AttributeError → 500。"""
        _, token = register_and_login(test_client)
        _, _, third = self._build_nested(test_client, token)

        # 人为制造脏数据：把 L3 的 parent_id 指向一个不存在的文件夹
        db_session.exec(
            text("UPDATE folder SET parent_id = :p WHERE id = :i"),
            params={"p": MISSING_FOLDER_ID, "i": decode_id(third["id"])},
        )
        db_session.commit()

        owner = db_session.exec(
            select(Folder).where(Folder.id == decode_id(third["id"]))
        ).first()
        crumbs = FolderService(db_session).get_folder_path_breadcrumbs(
            user_id=owner.user_id, folder_id=decode_id(third["id"])
        )
        assert [c[0] for c in crumbs] == [decode_id(third["id"])]

    def test_parent_cycle_is_bounded(self, test_client, db_session):
        """parent_id 成环必须有兜底并明确报错，否则请求线程会一直自旋。

        当前实现契约：检测到环或层级超过 MAX_FOLDER_DEPTH 时抛 409
        BusinessException（FOLDER_ANCESTRY_INVALID_EXCEPTION_MESSAGE），
        而不是静默返回一段截断的面包屑。
        """
        from app.exception.errors import BusinessException

        _, token = register_and_login(test_client)
        home, second, _ = self._build_nested(test_client, token)
        home_id, second_id = decode_id(home["id"]), decode_id(second["id"])

        # L1.parent_id = L2 且 L2.parent_id = L1，形成环
        db_session.exec(text("UPDATE folder SET parent_id = :p WHERE id = :i"),
                        params={"p": second_id, "i": home_id})
        db_session.commit()

        owner = db_session.exec(select(Folder).where(Folder.id == home_id)).first()

        with pytest.raises(BusinessException) as excinfo:
            FolderService(db_session).get_folder_path_breadcrumbs(
                user_id=owner.user_id, folder_id=home_id
            )
        assert excinfo.value.code == status.HTTP_409_CONFLICT
