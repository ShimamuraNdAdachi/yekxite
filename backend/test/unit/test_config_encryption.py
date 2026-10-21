"""配置校验单测：加密分块布局与 OSS 分片下限的约束必须在加载期就暴露。

背景：客户端加密按 encryption.default_chunk_size 切块，非末块长度受 OSS「非末块 >= 100KiB」
约束；若配置写错（分块过小 / 批次超过单次上限 / 两处 chunk_size 不一致），
运行时表现为「上传必定失败」或「/part-urls 直接 400」，因此改为加载期拒绝。
"""
import pytest
from pydantic import ValidationError

from app.core.config import Config, EncryptionConfig


def _encryption_config(**overrides) -> dict:
    data = {
        "enabled": True,
        "algorithm": "AES-256-GCM-CHUNKED",
        "master_key_version": 1,
        "min_part_size": 102400,
        "default_chunk_size": 5 * 1024 * 1024,
        "default_part_url_batch_size": 20,
        "max_part_url_batch_size": 100,
    }
    data.update(overrides)
    return data


class TestEncryptionConfigValidation:
    def test_valid_config_passes(self):
        config = EncryptionConfig.model_validate(_encryption_config())
        assert config.default_chunk_size == 5 * 1024 * 1024

    def test_chunk_size_below_min_part_size_rejected(self):
        """分块小于 OSS 非末块下限：所有多分片上传都会被 OSS 拒绝，必须在加载期拦住。"""
        with pytest.raises(ValidationError) as exc:
            EncryptionConfig.model_validate(_encryption_config(default_chunk_size=65536))

        assert "default_chunk_size" in str(exc.value)
        assert "min_part_size" in str(exc.value)

    def test_chunk_size_equal_to_min_part_size_allowed(self):
        """恰好等于下限是合法的（OSS 允许 100KiB 的非末块）。"""
        config = EncryptionConfig.model_validate(
            _encryption_config(min_part_size=102400, default_chunk_size=102400)
        )
        assert config.default_chunk_size == config.min_part_size

    def test_default_batch_exceeding_max_batch_rejected(self):
        """首批签发数量超过单次申请上限，会让前端拿到的批次直接被 /part-urls 拒绝。"""
        with pytest.raises(ValidationError) as exc:
            EncryptionConfig.model_validate(
                _encryption_config(default_part_url_batch_size=200, max_part_url_batch_size=100)
            )

        assert "default_part_url_batch_size" in str(exc.value)
        assert "max_part_url_batch_size" in str(exc.value)


class TestInstantUploadPolicy:
    """秒传总开关优先于加密去重开关。"""

    def test_master_switch_off_disables_everything(self, monkeypatch):
        monkeypatch.setattr(Config.local_storage.upload, "instant_upload_enabled", False)
        monkeypatch.setattr(Config.encryption, "dedup_enabled_for_encrypted", True)

        assert Config.is_instant_upload_enabled(encrypted=False) is False
        assert Config.is_instant_upload_enabled(encrypted=True) is False

    def test_master_switch_on_enables_plaintext(self, monkeypatch):
        monkeypatch.setattr(Config.local_storage.upload, "instant_upload_enabled", True)

        assert Config.is_instant_upload_enabled(encrypted=False) is True

    def test_encrypted_requires_both_switches(self, monkeypatch):
        monkeypatch.setattr(Config.local_storage.upload, "instant_upload_enabled", True)
        monkeypatch.setattr(Config.encryption, "dedup_enabled_for_encrypted", False)
        assert Config.is_instant_upload_enabled(encrypted=True) is False

        monkeypatch.setattr(Config.encryption, "dedup_enabled_for_encrypted", True)
        assert Config.is_instant_upload_enabled(encrypted=True) is True


class TestLoadedConfigConsistency:
    """真实配置文件（config.yml）必须自洽。"""

    def test_plaintext_and_encrypted_chunk_size_agree(self):
        assert (
            Config.local_storage.chunk.default_chunk_size
            == Config.encryption.default_chunk_size
        )

    def test_encryption_chunk_layout_is_valid(self):
        assert Config.encryption.default_chunk_size >= Config.encryption.min_part_size
        assert (
            Config.encryption.default_part_url_batch_size
            <= Config.encryption.max_part_url_batch_size
        )
