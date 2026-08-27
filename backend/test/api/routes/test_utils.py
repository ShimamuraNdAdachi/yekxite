from fastapi import status

from app.constant.url import UTILS_URL, UTILS_HEALTH_CHECK_URL, API_URL, V1_URL

TEST_URL = f"/{API_URL}/{V1_URL}/{UTILS_URL}"


# import requests
# from fastapi.testclient import TestClient
# from app.main import app
# BASE_URL = "/api/v1/utils"
# client = TestClient(app)

def test_health_check(test_client):
    url = f"{TEST_URL}/{UTILS_HEALTH_CHECK_URL}"
    # 发送 GET 请求
    response = test_client.get(url)

    # 1. 断言：状态码为 200（请求成功）
    assert response.status_code == status.HTTP_200_OK, "GET request failed"

    # 2. 解析响应 JSON
    data = response.json()
    assert data["message"] == "alive", "message wrong"
