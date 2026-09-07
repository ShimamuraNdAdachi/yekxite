import os
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# 测试数据库隔离：必须在导入 app 之前设置，确保测试使用独立的 test.db
# （Config 读取环境变量优先于 .env，此处覆盖 DATABASE_URL 避免污染 dev.db）
# ---------------------------------------------------------------------------
TEST_DB_FILE = Path(__file__).resolve().parent / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE.as_posix()}"
# 测试用固定加密密钥：避免测试依赖 .env，保证隔离与可重复
os.environ["ARTICLE_ENCRYPTION_KEY"] = "test-only-article-encryption-key"

# 每次测试会话前删除旧库，保证干净可重复的环境
if TEST_DB_FILE.exists():
    TEST_DB_FILE.unlink()

import pytest
from fastapi.testclient import TestClient
from fastapi import status

from main import app
from app.constant.url import API_URL, V1_URL, AUTH_URL, SIGN_UP_URL, SIGN_IN_URL
from test.utils import generate_real_username


def pytest_collection_modifyitems(config, items):
    # 核心：强制按 文件名 + 函数名数字 排序
    def sort_key(item):
        # 拆分数字，实现 1<2<3<4
        return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', item.name)]

    # 关键：对 同一个测试文件 的用例强行重新排序
    items.sort(key=sort_key)

    # 打印验证（你已经看到这里是对的）
    print("\n==== Final execution order ====")
    for item in items:
        print(item.name)


# 额外加一层保险：强制pytest使用我们的排序
@pytest.hookimpl(tryfirst=True)
def pytest_collection_finish(session):
    session.items.sort(key=lambda x: x.name)


@pytest.fixture(scope="module")
def test_client():
    with TestClient(app) as client:
        yield client


def test_app_exists():
    assert app is not None
    assert hasattr(app, "router")


@pytest.fixture
def auth_token(test_client) -> str:
    """提供一个已注册并登录的可用 Access Token"""
    user_name = generate_real_username()
    password = "TestPassword"

    # 注册
    reg_url = f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_UP_URL}"
    reg_res = test_client.post(reg_url, json={"user_name": user_name, "password": password})
    assert reg_res.status_code == status.HTTP_201_CREATED, f"Fixture Setup: User registration failed,detail:{reg_res.json()}"

    # 登录
    login_url = f"/{API_URL}/{V1_URL}/{AUTH_URL}/{SIGN_IN_URL}"
    login_res = test_client.post(login_url, json={"unique_identifier": user_name, "password": password})
    assert login_res.status_code == status.HTTP_200_OK, "Fixture Setup: User login failed"

    return login_res.json()["data"]["access_token"]


@pytest.fixture
def auth_headers(auth_token) -> dict:
    """返回鉴权 Header"""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture
def db_session():
    """提供一个独立数据库会话，用于测试内直接构造数据（如秒传所需的 FileEntity）。"""
    from app.db.session import get_db

    gen = get_db()
    session = next(gen)
    try:
        yield session
        session.commit()
    finally:
        session.close()


def pytest_assertrepr_compare(config, op, left, right):
    # 设置显示的最大长度，None 表示不限制
    config._maxsize = None
