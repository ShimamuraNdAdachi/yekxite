import os
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# 测试数据库隔离：必须在导入 app 之前设置，确保测试使用独立的临时库
# （Config 读取环境变量优先于 .env，此处覆盖 DATABASE_URL 避免污染 dev.db）
# ---------------------------------------------------------------------------
# 文件名带 pid：并发跑两次 pytest 时不会互相删除/争用同一个库文件
TEST_DB_FILE = Path(__file__).resolve().parent / f"test-{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE.as_posix()}"

# 测试所需的最小配置：全部使用占位值，使测试套件不依赖被 gitignore 的 backend/.env。
# Configuration(BaseSettings) 缺少任意一项都会在导入期直接报错。
_TEST_ENV = {
    "ARTICLE_ENCRYPTION_KEY": "test-only-article-encryption-key",
    "E2EE_MASTER_KEY": "test-only-e2ee-master-key",
    # E2EE keyring 与写版本显式固定为 v1：本机 .env 可能处于轮换中（keyring 含 v2、
    # ENCRYPTION__MASTER_KEY_VERSION=2），测试不能随本地轮换状态变化。
    "E2EE_MASTER_KEYS": '{"1": "test-only-e2ee-master-key"}',
    "ENCRYPTION__MASTER_KEY_VERSION": "1",
    # 长度 >= 32 字节：PyJWT 对 HS256 会警告短密钥（InsecureKeyLengthWarning）
    "JWT_SECRET_KEY": "test-only-jwt-secret-key-at-least-32-bytes-long",
    "ID_SECRET_SALT": "test-only-id-salt",
    "OSS_ACCESS_KEY_ID": "test-only-oss-key-id",
    "OSS_ACCESS_KEY_SECRET": "test-only-oss-key-secret",
    "ROLE_ARN_FOR_OSS_UPLOAD": "acs:ram::test-only:role/test",
    "OSS_REGION": "cn-test",
    "OSS_BUCKET": "test-bucket",
    "OSS_CALLBACK_URL": "http://testserver",
}
for _key, _value in _TEST_ENV.items():
    os.environ.setdefault(_key, _value)

# 每次测试会话前删除旧库，保证干净可重复的环境
if TEST_DB_FILE.exists():
    TEST_DB_FILE.unlink()

import pytest
from fastapi.testclient import TestClient

from main import app


def pytest_collection_modifyitems(config, items):
    """按「文件名 + 函数名中的数字」排序，保证 test_2 排在 test_10 之前。"""

    def sort_key(item):
        return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', item.name)]

    items.sort(key=sort_key)


@pytest.fixture(scope="module")
def test_client():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def db_session():
    """提供一个独立数据库会话，用于测试内直接构造数据（如秒传所需的 FileEntity）。"""
    from app.db.session import get_db

    gen = get_db()
    session = next(gen)
    try:
        yield session
    finally:
        session.close()
