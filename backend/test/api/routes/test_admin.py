from fastapi import status
from sqlmodel import select

from app.constant.url import (
    API_URL,
    V1_URL,
    ADMIN_URL,
    ADMIN_USER_LIST_URL,
    ADMIN_USER_ROLE_URL,
)
from app.entity.persistent.user import User
from app.enum.role import Role
from app.enum.permission import Permission, ROLE_PERMISSIONS
from app.utils.id import encode_id
from test.utils import register_and_login

BASE = f"/{API_URL}/{V1_URL}/{ADMIN_URL}"
LIST_URL = f"{BASE}/{ADMIN_USER_LIST_URL}"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _user_id(db_session, user_name):
    return db_session.exec(select(User).where(User.user_name == user_name)).first().id


def _set_role(db_session, user_name, role):
    user = db_session.exec(select(User).where(User.user_name == user_name)).first()
    user.role = role
    db_session.add(user)
    db_session.commit()


class TestPermissionMapping:
    def test_admin_has_user_manage(self):
        assert Permission.USER_MANAGE in ROLE_PERMISSIONS[Role.ADMIN]

    def test_user_and_guest_have_no_permissions(self):
        assert ROLE_PERMISSIONS[Role.USER] == frozenset()
        assert ROLE_PERMISSIONS[Role.GUEST] == frozenset()


class TestAdminUsersList:
    def test_requires_auth(self, test_client):
        res = test_client.get(LIST_URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_normal_user_forbidden(self, test_client):
        _, token = register_and_login(test_client)
        res = test_client.get(LIST_URL, headers=_auth(token))
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert res.json()["success"] is False

    def test_admin_can_list(self, test_client, db_session):
        admin_name, token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)

        res = test_client.get(LIST_URL, headers=_auth(token))
        assert res.status_code == status.HTTP_200_OK, res.json()
        payload = res.json()["data"]
        assert payload["page"] == 1
        assert payload["page_size"] == 10
        assert payload["total"] >= 1
        items = payload["items"]
        assert any(u["user_name"] == admin_name for u in items)
        # 每个用户都带加密 id 和合法角色
        for u in items:
            assert isinstance(u["id"], str) and u["id"]
            assert u["role"] in ("admin", "user", "guest")

    def test_invalid_pagination_params(self, test_client, db_session):
        admin_name, token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)

        res = test_client.get(LIST_URL, headers=_auth(token), params={"page": 0})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

        res = test_client.get(LIST_URL, headers=_auth(token), params={"page_size": 0})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

        res = test_client.get(LIST_URL, headers=_auth(token), params={"page_size": 101})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


class TestAdminUpdateRole:
    def test_admin_can_update_other_user_role(self, test_client, db_session):
        admin_name, admin_token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)

        target_name, _ = register_and_login(test_client)
        target_id = encode_id(_user_id(db_session, target_name))

        url = f"{LIST_URL}/{target_id}/{ADMIN_USER_ROLE_URL}"
        res = test_client.post(url, headers=_auth(admin_token), json={"role": "admin"})
        assert res.status_code == status.HTTP_200_OK, res.json()
        data = res.json()["data"]
        assert data["user_name"] == target_name
        assert data["role"] == "admin"

    def test_admin_cannot_change_own_role(self, test_client, db_session):
        admin_name, token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)
        admin_id = encode_id(_user_id(db_session, admin_name))

        url = f"{LIST_URL}/{admin_id}/{ADMIN_USER_ROLE_URL}"
        res = test_client.post(url, headers=_auth(token), json={"role": "user"})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_normal_user_cannot_update_role(self, test_client, db_session):
        target_name, _ = register_and_login(test_client)
        target_id = encode_id(_user_id(db_session, target_name))

        _, normal_token = register_and_login(test_client)
        url = f"{LIST_URL}/{target_id}/{ADMIN_USER_ROLE_URL}"
        res = test_client.post(url, headers=_auth(normal_token), json={"role": "admin"})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_update_role_user_not_found(self, test_client, db_session):
        admin_name, token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)

        url = f"{LIST_URL}/{encode_id(999999)}/{ADMIN_USER_ROLE_URL}"
        res = test_client.post(url, headers=_auth(token), json={"role": "admin"})
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_role_change_takes_effect_immediately(self, test_client, db_session):
        admin_name, admin_token = register_and_login(test_client)
        _set_role(db_session, admin_name, Role.ADMIN)

        target_name, target_token = register_and_login(test_client)
        target_id = encode_id(_user_id(db_session, target_name))

        url = f"{LIST_URL}/{target_id}/{ADMIN_USER_ROLE_URL}"
        res = test_client.post(url, headers=_auth(admin_token), json={"role": "admin"})
        assert res.status_code == status.HTTP_200_OK

        # 目标用户旧 token 无需重新登录，即可访问 admin 列表（角色实时从 DB 读取）
        res = test_client.get(LIST_URL, headers=_auth(target_token))
        assert res.status_code == status.HTTP_200_OK
