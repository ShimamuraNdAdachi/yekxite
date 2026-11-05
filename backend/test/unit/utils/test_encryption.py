import pytest
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Config
from app.utils.encryption import (
    encrypt_text,
    decrypt_text,
    unwrap_data_key,
    wrap_data_key,
    EncryptedText,
)

# 测试环境的 E2EE keyring 来自 conftest 的 E2EE_MASTER_KEY（v1）
KEY_VERSION = Config.encryption.master_key_version


class TestEncryptText:
    def test_returns_ascii_str(self):
        token = encrypt_text("hello")
        assert isinstance(token, str)

    def test_ciphertext_differs_from_plaintext(self):
        token = encrypt_text("hello")
        assert token != "hello"
        assert "hello" not in token

    def test_non_deterministic(self):
        assert encrypt_text("same") != encrypt_text("same")

    @pytest.mark.parametrize(
        "value",
        ["", "a", "hello world", "中文内容", "emoji 😀🚀", "multi\nline\ttext", "0" * 1000],
    )
    def test_roundtrip(self, value):
        assert decrypt_text(encrypt_text(value)) == value


class TestDecryptText:
    def test_invalid_token_raises(self):
        with pytest.raises(InvalidToken):
            decrypt_text("not-a-valid-token")

    def test_ciphertext_from_other_key_raises(self):
        other = Fernet(Fernet.generate_key())
        token = other.encrypt(b"data").decode("ascii")
        with pytest.raises(InvalidToken):
            decrypt_text(token)


class TestWrapDataKey:
    """E2EE 主密钥包裹/解包：加密文件 DEK 的存取基础。"""

    def test_roundtrip_preserves_bytes(self):
        raw_key = bytes(range(32))
        assert unwrap_data_key(wrap_data_key(raw_key, KEY_VERSION), KEY_VERSION) == raw_key

    def test_roundtrip_arbitrary_length(self):
        assert unwrap_data_key(wrap_data_key(b"a", KEY_VERSION), KEY_VERSION) == b"a"
        assert unwrap_data_key(wrap_data_key(bytes(64), KEY_VERSION), KEY_VERSION) == bytes(64)

    def test_wrapped_key_is_ascii_and_not_plaintext(self):
        raw_key = b"\x01\x02" * 16
        token = wrap_data_key(raw_key, KEY_VERSION)
        assert isinstance(token, str)
        token.encode("ascii")  # 必须可存入 TEXT 列
        assert token != raw_key.decode("latin-1")

    def test_non_deterministic(self):
        raw_key = bytes(range(32))
        assert wrap_data_key(raw_key, KEY_VERSION) != wrap_data_key(raw_key, KEY_VERSION)

    def test_article_key_cannot_unwrap_master_wrapped_key(self):
        """文章密钥与 E2EE 主密钥必须隔离：不得互相解包。"""
        from app.utils.encryption import _fernet_for

        token = wrap_data_key(bytes(range(32)), KEY_VERSION)
        article_fernet = _fernet_for(Config.ARTICLE_ENCRYPTION_KEY)
        with pytest.raises(InvalidToken):
            article_fernet.decrypt(token.encode("ascii"))

    def test_unwrap_invalid_token_raises(self):
        with pytest.raises(InvalidToken):
            unwrap_data_key("not-a-valid-token", KEY_VERSION)


class TestEncryptedTextTypeDecorator:
    def test_bind_none(self):
        assert EncryptedText().process_bind_param(None, None) is None

    def test_bind_encrypts(self):
        value = "secret"
        bound = EncryptedText().process_bind_param(value, None)
        assert isinstance(bound, str)
        assert bound != value

    def test_result_none(self):
        assert EncryptedText().process_result_value(None, None) is None

    def test_bind_result_roundtrip(self):
        td = EncryptedText()
        value = "roundtrip 中文 😀"
        assert td.process_result_value(td.process_bind_param(value, None), None) == value
