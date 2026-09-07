import pytest
from cryptography.fernet import Fernet, InvalidToken

from app.utils.encryption import encrypt_text, decrypt_text, EncryptedText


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
