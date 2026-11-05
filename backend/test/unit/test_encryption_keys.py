"""E2EE 主密钥版本分派与轮换（E2EE-01）的单元测试。

覆盖三层：
- 配置层：``E2EE_MASTER_KEYS`` JSON keyring 解析、旧 ``E2EE_MASTER_KEY`` 的 v1 回退与启动校验；
- 工具层：括号内显式版本，旧版本 token 不能被新版本密钥解包；
- 服务层：按 ``file_encryption.key_version`` 解包、密钥侧失败映射为领域异常、rewrap 迁移。
"""

import asyncio
import base64
import itertools
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone

import pytest
from cryptography.fernet import InvalidToken
from sqlalchemy import delete

from app.core.config import Config, build_master_keyring
from app.db.database import init_db
from app.entity.persistent.file_encryption import FileEncryption
from app.exception import handler as exception_handler
from app.exception.errors import EncryptionKeyUnavailableException
from app.service.file_encryption_service import FileEncryptionService
from app.utils import encryption as encryption_utils
from app.utils.encryption import (
    SUPPORTED_WRAPPING_SCHEMES,
    UnknownMasterKeyVersionError,
    build_master_fernets,
    current_master_key_version,
    unwrap_data_key,
    wrap_data_key,
)

# 本模块部分用例直接使用 db_session，不经 TestClient，需显式建表
init_db()

_FILE_ID_SEQ = itertools.count(9_000_000)

DEFAULT_SECRETS = {
    1: "test-only-e2ee-master-key",
    2: "test-only-e2ee-master-key-v2",
}
DEFAULT_WRAPPING_SCHEME = "server_master_v1"


def _install_keyring(
        monkeypatch,
        *,
        current: int = 2,
        secrets: dict[int, str] | None = None,
) -> None:
    """替换进程级 keyring 与当前写入版本（模拟轮换后的双读配置）。"""
    monkeypatch.setattr(
        encryption_utils,
        "_master_fernets",
        build_master_fernets(secrets or DEFAULT_SECRETS),
    )
    monkeypatch.setattr(Config.encryption, "master_key_version", current)


def _build_record(
        *,
        key_version: int,
        wrapped_key: str | None = None,
        raw_key: bytes = b"\x07" * 32,
        wrapping_scheme: str = DEFAULT_WRAPPING_SCHEME,
) -> FileEncryption:
    return FileEncryption(
        file_id=next(_FILE_ID_SEQ),
        owner_user_id=1,
        algorithm="AES-256-GCM-CHUNKED",
        wrapping_scheme=wrapping_scheme,
        key_version=key_version,
        wrapped_key=wrapped_key if wrapped_key is not None else wrap_data_key(raw_key, key_version),
        chunk_size=5 * 1024 * 1024,
        chunk_count=1,
        content_nonce="ab" * 8,
        ciphertext_size=1024 + 16,
        created_at=datetime.now(timezone.utc),
    )


def _seed(db_session, **kwargs) -> FileEncryption:
    record = _build_record(**kwargs)
    db_session.add(record)
    db_session.commit()
    db_session.refresh(record)
    return record


@pytest.fixture
def isolated_encryption_table(db_session):
    """rewrap 会扫描整张表：用例前后清空，避免影响其它模块的加密记录。"""
    db_session.execute(delete(FileEncryption))
    db_session.commit()
    yield
    db_session.execute(delete(FileEncryption))
    db_session.commit()


# ---------------------------------------------------------------------------
# 配置层：keyring 解析与启动校验
# ---------------------------------------------------------------------------

class TestBuildMasterKeyring:
    def test_legacy_single_key_is_v1(self):
        assert build_master_keyring(None, "legacy-secret", required_version=1) == {1: "legacy-secret"}

    def test_json_keyring_uses_integer_versions(self):
        keyring = build_master_keyring(
            '{"1": "secret-1", "2": "secret-2"}', None, required_version=2
        )
        assert keyring == {1: "secret-1", 2: "secret-2"}

    def test_json_without_v1_backfills_legacy_key(self):
        """滚动轮换：.env 还留着旧 E2EE_MASTER_KEY，E2EE_MASTER_KEYS 只新增 v2。"""
        keyring = build_master_keyring(
            '{"2": "secret-2"}', "legacy-secret", required_version=2
        )
        assert keyring == {1: "legacy-secret", 2: "secret-2"}

    def test_json_v1_takes_precedence_over_conflicting_legacy(self):
        with pytest.warns(UserWarning, match="differs from E2EE_MASTER_KEYS"):
            keyring = build_master_keyring(
                '{"1": "json-secret"}', "legacy-secret", required_version=1
            )
        assert keyring == {1: "json-secret"}

    def test_missing_all_sources_rejected(self):
        with pytest.raises(ValueError, match="not configured"):
            build_master_keyring(None, None, required_version=1)

    def test_current_write_version_must_exist(self):
        with pytest.raises(ValueError, match="master_key_version \\(3\\)"):
            build_master_keyring('{"1": "secret-1"}', None, required_version=3)

    @pytest.mark.parametrize(
        "encoded",
        [
            "",
            "not-json",
            "[]",
            "{}",
            '{"0": "secret"}',
            '{"v1": "secret"}',
            '{"1": ""}',
            '{"1": 123}',
        ],
    )
    def test_invalid_keyring_forms_rejected(self, encoded):
        with pytest.raises(ValueError):
            build_master_keyring(encoded, None, required_version=1)

    def test_loaded_config_contains_current_write_version(self):
        assert Config.encryption.master_key_version in Config.master_keyring


# ---------------------------------------------------------------------------
# 工具层：显式版本包裹/解包
# ---------------------------------------------------------------------------

class TestVersionedWrap:
    def test_current_version_follows_config(self, monkeypatch):
        _install_keyring(monkeypatch, current=2)
        assert current_master_key_version() == 2

    def test_same_version_roundtrip(self, monkeypatch):
        _install_keyring(monkeypatch)
        raw_key = bytes(range(32))
        assert unwrap_data_key(wrap_data_key(raw_key, 2), 2) == raw_key

    def test_token_wrapped_at_v1_cannot_be_unwrapped_with_v2(self, monkeypatch):
        _install_keyring(monkeypatch)
        token = wrap_data_key(b"k" * 32, 1)
        with pytest.raises(InvalidToken):
            unwrap_data_key(token, 2)

    def test_unknown_version_raises_domain_error(self, monkeypatch):
        _install_keyring(monkeypatch)
        with pytest.raises(UnknownMasterKeyVersionError) as exc_info:
            wrap_data_key(b"k" * 32, 99)
        assert exc_info.value.version == 99

        with pytest.raises(UnknownMasterKeyVersionError):
            unwrap_data_key(wrap_data_key(b"k" * 32, 2), 99)

    def test_wrapping_scheme_constant_is_supported(self):
        assert DEFAULT_WRAPPING_SCHEME in SUPPORTED_WRAPPING_SCHEMES


# ---------------------------------------------------------------------------
# 服务层：按记录版本解包 + 领域异常
# ---------------------------------------------------------------------------

class TestUnwrapDispatch:
    def test_build_metadata_dispatches_by_record_version(self, monkeypatch):
        """当前写入版本已切到 v2，历史 v1 记录仍必须能解包。"""
        _install_keyring(monkeypatch, current=2)
        raw_key = os.urandom(32)
        record = _build_record(key_version=1, raw_key=raw_key)

        metadata = FileEncryptionService.build_metadata(record)

        assert base64.b64decode(metadata.key) == raw_key
        assert metadata.chunk_count == 1
        assert metadata.plaintext_size == 1024

    def test_unknown_key_version_maps_to_domain_error(self, monkeypatch):
        _install_keyring(monkeypatch, current=2, secrets={2: "secret-2"})
        # 用已下线的 v1 密钥包裹，记录仍声明 key_version=1
        token = build_master_fernets({1: "retired-secret"})[1].encrypt(b"k" * 32).decode("ascii")
        record = _build_record(key_version=1, wrapped_key=token)

        with pytest.raises(EncryptionKeyUnavailableException) as exc_info:
            FileEncryptionService.unwrap(record)

        exc = exc_info.value
        assert exc.code == 500
        assert exc.reason == "unknown_key_version"
        assert exc.key_version == 1
        assert exc.file_id == record.file_id
        assert exc.detail["reason"] == "unknown_key_version"

    def test_invalid_token_maps_to_domain_error(self, monkeypatch):
        _install_keyring(monkeypatch)
        record = _build_record(key_version=1, wrapped_key="not-a-valid-token")

        with pytest.raises(EncryptionKeyUnavailableException) as exc_info:
            FileEncryptionService.unwrap(record)

        assert exc_info.value.reason == "invalid_token"
        assert exc_info.value.detail["file_id"] == record.file_id

    def test_non_ascii_wrapped_key_maps_to_domain_error(self, monkeypatch):
        _install_keyring(monkeypatch)
        record = _build_record(key_version=1, wrapped_key="中文字符")

        with pytest.raises(EncryptionKeyUnavailableException) as exc_info:
            FileEncryptionService.unwrap(record)

        assert exc_info.value.reason == "invalid_token"

    def test_unsupported_wrapping_scheme_maps_to_domain_error(self, monkeypatch):
        _install_keyring(monkeypatch)
        record = _build_record(key_version=1, wrapping_scheme="user_pubkey_v1")

        with pytest.raises(EncryptionKeyUnavailableException) as exc_info:
            FileEncryptionService.unwrap(record)

        assert exc_info.value.reason == "unsupported_wrapping_scheme"
        assert exc_info.value.wrapping_scheme == "user_pubkey_v1"

    def test_error_handler_returns_structured_500(self):
        """映射后的领域异常必须返回统一信封，而不是裸 500。"""
        exc = EncryptionKeyUnavailableException(
            reason="unknown_key_version",
            key_version=1,
            wrapping_scheme=DEFAULT_WRAPPING_SCHEME,
            file_id=123,
            extra={"task_id": 456},
        )

        response = asyncio.run(
            exception_handler.encryption_key_unavailable_exception_handler(None, exc)
        )
        body = json.loads(response.body)

        assert response.status_code == 500
        assert body["success"] is False
        assert body["message"] == "file encryption key unavailable"
        assert body["detail"]["reason"] == "unknown_key_version"
        assert body["detail"]["file_id"] == 123
        assert body["detail"]["task_id"] == 456


class TestCreateForFile:
    def test_wraps_with_current_write_version(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch, current=2)
        raw_key = os.urandom(32)

        record = FileEncryptionService(db_session).create_for_file(
            file_id=next(_FILE_ID_SEQ),
            owner_user_id=1,
            algorithm="AES-256-GCM-CHUNKED",
            wrapping_scheme=DEFAULT_WRAPPING_SCHEME,
            raw_key=raw_key,
            chunk_size=5 * 1024 * 1024,
            chunk_count=1,
            content_nonce="ab" * 8,
            ciphertext_size=1024 + 16,
        )

        assert record.key_version == 2
        assert unwrap_data_key(record.wrapped_key, 2) == raw_key
        with pytest.raises(InvalidToken):
            unwrap_data_key(record.wrapped_key, 1)

    def test_unsupported_scheme_rejected_before_write(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch)

        with pytest.raises(EncryptionKeyUnavailableException) as exc_info:
            FileEncryptionService(db_session).create_for_file(
                file_id=next(_FILE_ID_SEQ),
                owner_user_id=1,
                algorithm="AES-256-GCM-CHUNKED",
                wrapping_scheme="user_pubkey_v1",
                raw_key=os.urandom(32),
                chunk_size=5 * 1024 * 1024,
                chunk_count=1,
                content_nonce="ab" * 8,
                ciphertext_size=1024 + 16,
            )

        assert exc_info.value.reason == "unsupported_wrapping_scheme"


# ---------------------------------------------------------------------------
# 服务层：rewrap 迁移
# ---------------------------------------------------------------------------

class TestCountByKeyVersion:
    def test_groups_by_version(self, db_session, isolated_encryption_table, monkeypatch):
        _install_keyring(monkeypatch)
        _seed(db_session, key_version=1)
        _seed(db_session, key_version=1)
        _seed(db_session, key_version=2)

        assert FileEncryptionService(db_session).count_by_key_version() == {1: 2, 2: 1}


class TestRewrapStaleKeys:
    def test_dry_run_verifies_without_writing(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch)
        _seed(db_session, key_version=1)
        _seed(db_session, key_version=1)
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys(dry_run=True)

        assert result.dry_run is True
        assert (result.scanned, result.verified, result.rewrapped) == (2, 2, 0)
        assert service.count_by_key_version() == {1: 2}

    def test_rewraps_in_batches_and_preserves_dek(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch)
        raw_key_1 = bytes(range(32))
        raw_key_2 = os.urandom(32)
        first = _seed(db_session, key_version=1, raw_key=raw_key_1)
        second = _seed(db_session, key_version=1, raw_key=raw_key_2)
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys(batch_size=1)

        assert (result.target_version, result.scanned, result.rewrapped) == (2, 2, 2)
        assert (result.failed, result.skipped, result.batches) == (0, 0, 2)
        assert service.count_by_key_version() == {2: 2}

        db_session.expire_all()
        for record, raw_key in ((first, raw_key_1), (second, raw_key_2)):
            refreshed = db_session.get(FileEncryption, record.id)
            assert refreshed.key_version == 2
            assert unwrap_data_key(refreshed.wrapped_key, 2) == raw_key
            with pytest.raises(InvalidToken):
                unwrap_data_key(refreshed.wrapped_key, 1)

    def test_source_version_filter_only_migrates_that_version(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch, secrets={**DEFAULT_SECRETS, 3: "secret-3"})
        _seed(db_session, key_version=1)
        _seed(db_session, key_version=3)
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys(source_version=1)

        assert (result.scanned, result.rewrapped) == (1, 1)
        assert service.count_by_key_version() == {2: 1, 3: 1}

    def test_limit_caps_scanned_rows(self, db_session, isolated_encryption_table, monkeypatch):
        _install_keyring(monkeypatch)
        for _ in range(3):
            _seed(db_session, key_version=1)
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys(limit=2)

        assert (result.scanned, result.rewrapped) == (2, 2)
        assert service.count_by_key_version() == {1: 1, 2: 2}

    def test_missing_source_key_is_reported_and_row_kept(
            self, db_session, isolated_encryption_table, monkeypatch
    ):
        _install_keyring(monkeypatch, secrets={2: "secret-2"})
        token = build_master_fernets({1: "retired-secret"})[1].encrypt(b"k" * 32).decode("ascii")
        record = _seed(db_session, key_version=1, wrapped_key=token)
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys()

        assert (result.scanned, result.rewrapped, result.failed) == (1, 0, 1)
        assert result.errors[0]["reason"] == "unknown_key_version"
        assert result.errors[0]["file_id"] == record.file_id
        assert service.count_by_key_version() == {1: 1}

    def test_invalid_token_is_reported(self, db_session, isolated_encryption_table, monkeypatch):
        _install_keyring(monkeypatch)
        _seed(db_session, key_version=1, wrapped_key="not-a-valid-token")

        result = FileEncryptionService(db_session).rewrap_stale_keys()

        assert (result.rewrapped, result.failed) == (0, 1)
        assert result.errors[0]["reason"] == "invalid_token"

    def test_unsupported_scheme_is_skipped(self, db_session, isolated_encryption_table, monkeypatch):
        _install_keyring(monkeypatch)
        record = _seed(db_session, key_version=1, wrapping_scheme="user_pubkey_v1")
        service = FileEncryptionService(db_session)

        result = service.rewrap_stale_keys()

        assert (result.rewrapped, result.skipped, result.failed) == (0, 1, 0)
        assert result.errors[0]["reason"] == "unsupported_wrapping_scheme"
        refreshed = db_session.get(FileEncryption, record.id)
        assert refreshed.key_version == 1
        assert refreshed.wrapping_scheme == "user_pubkey_v1"

    def test_error_list_is_capped(self):
        from app.service.file_encryption_service import MAX_REWAP_ERRORS, RewrapResult

        result = RewrapResult(target_version=2, source_version=None, dry_run=False)
        record = _build_record(key_version=1, wrapped_key="x")

        for _ in range(MAX_REWAP_ERRORS + 2):
            FileEncryptionService._record_rewrap_error(
                result, record, reason="invalid_token"
            )

        assert len(result.errors) == MAX_REWAP_ERRORS
        assert result.errors_truncated == 2

    def test_invalid_batch_size_rejected(self, db_session):
        service = FileEncryptionService(db_session)
        with pytest.raises(ValueError, match="batch_size"):
            service.rewrap_stale_keys(batch_size=0)
        with pytest.raises(ValueError, match="limit"):
            service.rewrap_stale_keys(limit=0)

    def test_report_is_serializable(self, db_session, isolated_encryption_table, monkeypatch):
        """CLI 用 dataclasses.asdict + json.dumps 输出，必须可序列化。"""
        _install_keyring(monkeypatch)
        _seed(db_session, key_version=1)

        result = FileEncryptionService(db_session).rewrap_stale_keys(dry_run=True)

        assert json.dumps(asdict(result)) is not None
