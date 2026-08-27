from fastapi import status

from app.constant.url import API_URL, V1_URL, USER_URL, USER_ME_URL
from test.utils import register_and_login, generate_real_username

TEST_URL = f"/{API_URL}/{V1_URL}/{USER_URL}"


class TestGetMe:
    def test_get_me_success(self, test_client):
        user_name, token = register_and_login(test_client)
        url = f"{TEST_URL}/{USER_ME_URL}"
        res = test_client.post(url, headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["user_name"] == user_name
        assert data["role"] == "user"

    def test_get_me_no_token(self, test_client):
        url = f"{TEST_URL}/{USER_ME_URL}"
        res = test_client.post(url)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
        assert res.json()["success"] is False

    def test_get_me_invalid_token(self, test_client):
        url = f"{TEST_URL}/{USER_ME_URL}"
        res = test_client.post(url, headers={"Authorization": "Bearer invalid-token"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
