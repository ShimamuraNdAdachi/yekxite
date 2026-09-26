"""秒传（instant upload）的安全边界测试。

持有证明机制实现了三条防护，此前都没有测试：
- 挑战单次有效（防重放）
- 挑战会过期
- 挑战与用户绑定（防跨用户复用）
以及命中频率限流（压制哈希 oracle 探测）。
"""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import status

from app.constant.url import (
    FILE_UPLOAD_CREATE_UPLOAD_TASK_URL,
    FILE_UPLOAD_PROOF_URL,
)
from app.db.database import init_db
from app.entity.persistent.file import FileEntity
from app.enum.storage_type import StorageType
from app.repository import rate_limiter as rate_limiter_module
from app.repository.possession_proof_store import possession_proof_repository
from app.service.storage.storage_service import StorageService
from test.api.routes.file.test_upload import (
    UPLOAD_BASE,
    _auth,
    _compute_proof_hash,
    _fake_range_bytes,
    _fake_signature,
)
from test.utils import register_and_login

init_db()


@pytest.fixture(autouse=True)
def _reset_state():
    """限流器与挑战存储都是进程内单例，用例间必须重置。"""
    for limiter in (
        rate_limiter_module.instant_upload_user_limiter,
        rate_limiter_module.instant_upload_hash_limiter,
    ):
        limiter._events.clear()
        limiter._calls_since_sweep = 0
    possession_proof_repository._store.clear()
    yield
    for limiter in (
        rate_limiter_module.instant_upload_user_limiter,
        rate_limiter_module.instant_upload_hash_limiter,
    ):
        limiter._events.clear()
        limiter._calls_since_sweep = 0
    possession_proof_repository._store.clear()


@pytest.fixture(autouse=True)
def _stub_oss(monkeypatch):
    """签名与抽样读取都桩掉：本文件验证的是证明校验逻辑本身。"""
    monkeypatch.setattr(StorageService, "create_upload_signature", _fake_signature)
    monkeypatch.setattr(StorageService, "read_object_range_for_uri", _fake_range_bytes)


def _unique_hash() -> str:
    """生成不与其它测试文件冲突的 file_hash。

    test.db 在多次运行间保留，且 test_file.py 用 `"b" * 32` 之类固定哈希 seed 数据；
    这里若也用固定哈希，会因 size 不匹配而静默回退普通上传，导致找不到挑战。
    """
    return uuid4().hex * 2


def _seed_existing_file(db_session, file_hash: str, size: int = 100) -> FileEntity:
    file_entity = FileEntity(
        original_name="existing.bin",
        storage_type=StorageType.OSS,
        size=size,
        uri="bucket/existing.bin",
        hash=file_hash,
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(file_entity)
    db_session.commit()
    return file_entity


def _request_challenge(test_client, token, file_hash: str, size: int = 100):
    res = test_client.post(
        f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
        headers=_auth(token),
        json={
            "file_hash": file_hash,
            "file_size": size,
            "file_name": "copy.bin",
            "file_info": None,
            "parent_folder_id": None,
        },
    )
    assert res.status_code == status.HTTP_200_OK, res.json()
    return res.json()["data"].get("challenge")


def _submit_proof(test_client, token, challenge_token: str, proof_hash: str):
    return test_client.post(
        f"{UPLOAD_BASE}/{FILE_UPLOAD_PROOF_URL}",
        headers=_auth(token),
        json={"challenge_token": challenge_token, "proof_hash": proof_hash},
    )


class TestProofSingleUse:
    def test_replay_is_rejected(self, test_client, db_session):
        """同一挑战令牌第二次提交必须失败（单次有效，防重放）。"""
        file_hash = _unique_hash()
        _seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        challenge = _request_challenge(test_client, token, file_hash)
        assert challenge is not None, "should hit instant upload and return a challenge"

        proof_hash = _compute_proof_hash(challenge["challenge_token"], challenge["length"])

        first = _submit_proof(test_client, token, challenge["challenge_token"], proof_hash)
        assert first.status_code == status.HTTP_200_OK, first.json()

        replay = _submit_proof(test_client, token, challenge["challenge_token"], proof_hash)
        assert replay.status_code == status.HTTP_403_FORBIDDEN, replay.json()


class TestProofExpiry:
    def test_expired_challenge_is_rejected(self, test_client, db_session):
        file_hash = _unique_hash()
        _seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        challenge = _request_challenge(test_client, token, file_hash)
        proof_hash = _compute_proof_hash(challenge["challenge_token"], challenge["length"])

        # 把存储中的挑战改成已过期
        stored = possession_proof_repository._store[challenge["challenge_token"]]
        stored.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)

        res = _submit_proof(test_client, token, challenge["challenge_token"], proof_hash)
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()


class TestProofIsUserBound:
    def test_other_user_cannot_use_the_challenge(self, test_client, db_session):
        """挑战与签发用户绑定：他人拿到 token 也不能复用。"""
        file_hash = _unique_hash()
        _seed_existing_file(db_session, file_hash)

        _, victim_token = register_and_login(test_client)
        challenge = _request_challenge(test_client, victim_token, file_hash)
        proof_hash = _compute_proof_hash(challenge["challenge_token"], challenge["length"])

        _, intruder_token = register_and_login(test_client)
        res = _submit_proof(test_client, intruder_token, challenge["challenge_token"], proof_hash)
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()

    def test_unknown_token_is_rejected(self, test_client):
        _, token = register_and_login(test_client)
        res = _submit_proof(test_client, token, "0" * 64, "f" * 64)
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()


class TestProofWrongContent:
    def test_wrong_proof_hash_rejected(self, test_client, db_session):
        file_hash = _unique_hash()
        _seed_existing_file(db_session, file_hash)

        _, token = register_and_login(test_client)
        challenge = _request_challenge(test_client, token, file_hash)

        res = _submit_proof(test_client, token, challenge["challenge_token"], "f" * 64)
        assert res.status_code == status.HTTP_403_FORBIDDEN, res.json()


class TestInstantUploadRateLimit:
    def test_per_user_limit_triggers_429(self, test_client, db_session, monkeypatch):
        """秒传命中过于频繁应被限流（压制哈希 oracle 探测）。"""
        monkeypatch.setattr(
            rate_limiter_module.instant_upload_user_limiter, "max_requests", 1
        )
        _, token = register_and_login(test_client)

        first_hash = _unique_hash()
        _seed_existing_file(db_session, first_hash)
        assert _request_challenge(test_client, token, first_hash) is not None

        second_hash = _unique_hash()
        _seed_existing_file(db_session, second_hash)
        res = test_client.post(
            f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
            headers=_auth(token),
            json={
                "file_hash": second_hash,
                "file_size": 100,
                "file_name": "copy.bin",
                "file_info": None,
                "parent_folder_id": None,
            },
        )
        assert res.status_code == status.HTTP_429_TOO_MANY_REQUESTS, res.json()

    def test_size_mismatch_does_not_consume_instant_upload_quota(
        self, test_client, db_session, monkeypatch
    ):
        """size 不匹配会回退普通上传，不应被当作秒传命中而限流。"""
        monkeypatch.setattr(
            rate_limiter_module.instant_upload_user_limiter, "max_requests", 1
        )
        _, token = register_and_login(test_client)
        file_hash = _unique_hash()
        _seed_existing_file(db_session, file_hash, size=100)

        # 故意用错误 size 请求两次：都应回退普通上传（200 + signature），而不是 429
        for _ in range(2):
            res = test_client.post(
                f"{UPLOAD_BASE}/{FILE_UPLOAD_CREATE_UPLOAD_TASK_URL}",
                headers=_auth(token),
                json={
                    "file_hash": file_hash,
                    "file_size": 999,
                    "file_name": "copy.bin",
                    "file_info": None,
                    "parent_folder_id": None,
                },
            )
            assert res.status_code == status.HTTP_200_OK, res.json()
            assert "signature" in res.json()["data"]
