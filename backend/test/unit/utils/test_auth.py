from app.utils.auth import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)


class TestPasswordHash:
    def test_hash_and_verify(self):
        hashed = get_password_hash("secret123")
        assert hashed != "secret123"
        ok, new_hash = verify_password("secret123", hashed)
        assert ok is True

    def test_verify_wrong_password(self):
        hashed = get_password_hash("secret123")
        ok, new_hash = verify_password("wrong", hashed)
        assert ok is False


class TestToken:
    def test_access_token_roundtrip(self):
        token = create_access_token(subject="user-1")
        payload = decode_token(token)
        assert payload is not None
        assert payload["data"] == "user-1"
        assert payload["refresh"] is False
        assert "exp" in payload
        assert "jti" in payload

    def test_refresh_token_roundtrip(self):
        token = create_refresh_token(subject="user-1")
        payload = decode_token(token)
        assert payload["refresh"] is True

    def test_decode_invalid_token(self):
        assert decode_token("not-a-valid-token") is None
        assert decode_token("") is None
