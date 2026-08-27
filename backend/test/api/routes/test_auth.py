from fastapi import status

from app.constant.url import API_URL, V1_URL, AUTH_URL, SIGN_IN_URL, SIGN_UP_URL, LOG_OUT_URL
from test.utils import register_and_login, generate_real_username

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
