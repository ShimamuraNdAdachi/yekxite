from fastapi import status
from unittest.mock import patch

from app.constant.url import API_URL, V1_URL, AUTH_URL, REFRESH_TOKEN_URL, SIGN_IN_URL, SIGN_UP_URL, LOG_OUT_URL
from app.constant.value.auth import TOKEN_MAX_LENGTH
from test.utils import register_and_login, register_and_login_with_tokens, generate_real_username

TEST_URL = f"/{API_URL}/{V1_URL}/{AUTH_URL}"


class TestSignUp:
    def test_sign_up_success(self, test_client):
        user_name = generate_real_username()
        url = f"{TEST_URL}/{SIGN_UP_URL}"
        res = test_client.post(url, json={"user_name": user_name, "password": "Pass123"})
        assert res.status_code == status.HTTP_201_CREATED
        data = res.json()["data"]
        assert data["user_name"] == user_name
        assert data["role"] == "user"
        assert isinstance(data["id"], int)

    def test_sign_up_duplicate_username(self, test_client):
        user_name, _ = register_and_login(test_client)
        url = f"{TEST_URL}/{SIGN_UP_URL}"
        res = test_client.post(url, json={"user_name": user_name, "password": "Pass123"})
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert res.json()["success"] is False

    def test_sign_up_invalid_username(self, test_client):
        url = f"{TEST_URL}/{SIGN_UP_URL}"
        res = test_client.post(url, json={"user_name": "1invalid", "password": "Pass123"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.json()["success"] is False

    def test_sign_up_short_password(self, test_client):
        url = f"{TEST_URL}/{SIGN_UP_URL}"
        res = test_client.post(url, json={"user_name": generate_real_username(), "password": "a"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert res.json()["success"] is False


class TestSignIn:
    def test_sign_in_success(self, test_client):
        user_name = generate_real_username()
        password = "Pass123"
        register_and_login(test_client, user_name=user_name, password=password)

        url = f"{TEST_URL}/{SIGN_IN_URL}"
        res = test_client.post(url, json={"unique_identifier": user_name, "password": password})
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["access_token"]
        assert data["refresh_token"]
        assert data["user_name"] == user_name

    def test_sign_in_wrong_password(self, test_client):
        user_name, _ = register_and_login(test_client)
        url = f"{TEST_URL}/{SIGN_IN_URL}"
        res = test_client.post(url, json={"unique_identifier": user_name, "password": "WrongPass"})
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert res.json()["success"] is False

    def test_sign_in_unknown_user(self, test_client):
        url = f"{TEST_URL}/{SIGN_IN_URL}"
        res = test_client.post(url, json={"unique_identifier": "no_such_user", "password": "Pass123"})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_sign_in_with_email(self, test_client):
        user_name = generate_real_username()
        email = f"{user_name.lower()}@example.com"
        register_and_login(test_client, user_name=user_name, password="Pass123", email=email)

        url = f"{TEST_URL}/{SIGN_IN_URL}"
        res = test_client.post(url, json={"unique_identifier": email, "password": "Pass123"})
        assert res.status_code == status.HTTP_200_OK


class TestCurrentUser:
    """受保护接口只认 access_token，refresh_token 不能当凭证使用"""

    ME_URL = f"/{API_URL}/{V1_URL}/user/me"

    def test_access_token_accepted(self, test_client):
        _, token_data = register_and_login_with_tokens(test_client)
        res = test_client.post(
            self.ME_URL, headers={"Authorization": f"Bearer {token_data['access_token']}"}
        )
        assert res.status_code == status.HTTP_200_OK

    def test_refresh_token_rejected(self, test_client):
        _, token_data = register_and_login_with_tokens(test_client)
        res = test_client.post(
            self.ME_URL, headers={"Authorization": f"Bearer {token_data['refresh_token']}"}
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
        assert res.json()["success"] is False

    def test_oversized_token_rejected_before_decode(self, test_client):
        """超长令牌在依赖层就被拒绝，不进入解码与令牌存储查询"""
        with patch("app.service.auth_service.decode_token") as decode_token:
            res = test_client.post(
                self.ME_URL, headers={"Authorization": f"Bearer {'a' * (TOKEN_MAX_LENGTH + 1)}"}
            )

        assert res.status_code == status.HTTP_401_UNAUTHORIZED
        assert res.json()["success"] is False
        decode_token.assert_not_called()

    def test_token_at_length_limit_still_decoded(self, test_client):
        """恰好等于上限不拦截，仍交给解码流程处理"""
        with patch("app.service.auth_service.decode_token", return_value=None) as decode_token:
            res = test_client.post(
                self.ME_URL, headers={"Authorization": f"Bearer {'a' * TOKEN_MAX_LENGTH}"}
            )

        assert res.status_code == status.HTTP_401_UNAUTHORIZED
        decode_token.assert_called_once()


class TestLogOut:
    def test_log_out_success(self, test_client):
        _, token = register_and_login(test_client)
        url = f"{TEST_URL}/{LOG_OUT_URL}"
        res = test_client.post(url, headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["success"] is True

    def test_log_out_invalid_token(self, test_client):
        url = f"{TEST_URL}/{LOG_OUT_URL}"
        res = test_client.post(url, headers={"Authorization": "Bearer invalid-token"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_log_out_missing_token(self, test_client):
        url = f"{TEST_URL}/{LOG_OUT_URL}"
        res = test_client.post(url)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_log_out_revokes_refresh_token(self, test_client):
        """登出撤销的是整个会话：配对的 refresh_token 不能再换取 access_token"""
        _, token_data = register_and_login_with_tokens(test_client)
        url = f"{TEST_URL}/{LOG_OUT_URL}"
        res = test_client.post(url, headers={"Authorization": f"Bearer {token_data['access_token']}"})
        assert res.status_code == status.HTTP_200_OK

        refresh_res = test_client.post(
            f"{TEST_URL}/{REFRESH_TOKEN_URL}",
            json={"refresh_token": token_data["refresh_token"]}
        )
        assert refresh_res.status_code == status.HTTP_401_UNAUTHORIZED
        assert refresh_res.json()["success"] is False

    def test_log_out_does_not_affect_other_sessions(self, test_client):
        """同一账号另一台设备的会话不受影响（不能按用户 id 一刀切吊销）"""
        user_name = generate_real_username()
        password = "Pass123"
        _, first_session = register_and_login_with_tokens(test_client, user_name=user_name, password=password)
        # 第二次登录即"另一台设备"，避免重复注册同一用户名
        second_login = test_client.post(
            f"{TEST_URL}/{SIGN_IN_URL}",
            json={"unique_identifier": user_name, "password": password}
        )
        assert second_login.status_code == status.HTTP_200_OK
        second_session = second_login.json()["data"]

        log_out_res = test_client.post(
            f"{TEST_URL}/{LOG_OUT_URL}",
            headers={"Authorization": f"Bearer {first_session['access_token']}"}
        )
        assert log_out_res.status_code == status.HTTP_200_OK

        # 被登出的会话：access 与 refresh 都失效
        assert test_client.post(
            f"{TEST_URL}/{REFRESH_TOKEN_URL}",
            json={"refresh_token": first_session["refresh_token"]}
        ).status_code == status.HTTP_401_UNAUTHORIZED
        assert test_client.post(
            f"{TEST_URL}/{LOG_OUT_URL}",
            headers={"Authorization": f"Bearer {first_session['access_token']}"}
        ).status_code == status.HTTP_401_UNAUTHORIZED

        # 另一会话：access 仍可用，且仍能刷新
        me_url = f"/{API_URL}/{V1_URL}/user/me"
        assert test_client.post(
            me_url, headers={"Authorization": f"Bearer {second_session['access_token']}"}
        ).status_code == status.HTTP_200_OK
        refresh_res = test_client.post(
            f"{TEST_URL}/{REFRESH_TOKEN_URL}",
            json={"refresh_token": second_session["refresh_token"]}
        )
        assert refresh_res.status_code == status.HTTP_200_OK
        # 刷新出的新令牌仍属于原会话，用它登出同样只影响该会话
        new_access_token = refresh_res.json()["data"]["access_token"]
        assert test_client.post(
            f"{TEST_URL}/{LOG_OUT_URL}",
            headers={"Authorization": f"Bearer {new_access_token}"}
        ).status_code == status.HTTP_200_OK
        assert test_client.post(
            f"{TEST_URL}/{REFRESH_TOKEN_URL}",
            json={"refresh_token": second_session["refresh_token"]}
        ).status_code == status.HTTP_401_UNAUTHORIZED


class TestRefresh:
    """POST /auth/refresh：用 refresh_token 换取新的 access_token"""

    URL = f"{TEST_URL}/{REFRESH_TOKEN_URL}"

    def test_refresh_success_returns_usable_access_token(self, test_client):
        _, token_data = register_and_login_with_tokens(test_client)
        res = test_client.post(self.URL, json={"refresh_token": token_data["refresh_token"]})

        assert res.status_code == status.HTTP_200_OK
        body = res.json()
        assert body["success"] is True
        new_access_token = body["data"]["access_token"]
        assert new_access_token
        # 重新签发，不能与旧 access_token 相同
        assert new_access_token != token_data["access_token"]
        # 响应只暴露 access_token，不回显 refresh_token
        assert "refresh_token" not in body["data"]

        # 新令牌可正常用于受保护接口
        me_url = f"/{API_URL}/{V1_URL}/user/me"
        me_res = test_client.post(me_url, headers={"Authorization": f"Bearer {new_access_token}"})
        assert me_res.status_code == status.HTTP_200_OK

    def test_refresh_keeps_old_refresh_token_valid(self, test_client):
        """刷新不轮换 refresh_token，同一令牌可重复使用"""
        _, token_data = register_and_login_with_tokens(test_client)
        payload = {"refresh_token": token_data["refresh_token"]}

        first = test_client.post(self.URL, json=payload)
        second = test_client.post(self.URL, json=payload)

        assert first.status_code == status.HTTP_200_OK
        assert second.status_code == status.HTTP_200_OK
        assert first.json()["data"]["access_token"] != second.json()["data"]["access_token"]

    def test_refresh_with_access_token_rejected(self, test_client):
        """access_token 不能当 refresh_token 使用"""
        _, token_data = register_and_login_with_tokens(test_client)
        res = test_client.post(self.URL, json={"refresh_token": token_data["access_token"]})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
        assert res.json()["success"] is False

    def test_refresh_with_unknown_token(self, test_client):
        res = test_client.post(self.URL, json={"refresh_token": "not-a-real-token"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_refresh_with_expired_token(self, test_client):
        """签名/exp 校验失败时按无效刷新令牌处理"""
        _, token_data = register_and_login_with_tokens(test_client)
        with patch("app.service.auth_service.decode_token", return_value=None):
            res = test_client.post(self.URL, json={"refresh_token": token_data["refresh_token"]})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_refresh_missing_field(self, test_client):
        res = test_client.post(self.URL, json={})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_refresh_empty_token(self, test_client):
        res = test_client.post(self.URL, json={"refresh_token": ""})
        assert res.status_code == status.HTTP_400_BAD_REQUEST
