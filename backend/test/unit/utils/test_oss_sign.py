import base64
import json
import hashlib
import hmac

from app.utils.storage.oss.oss_sign import encode_oss_callback, hmacsha256


class TestEncodeOssCallback:
    def test_base64_of_json(self):
        params = {"callbackUrl": "http://example.com/cb", "callbackBody": "bucket=${bucket}"}
        expected = base64.b64encode(json.dumps(params).strip().encode()).decode()
        assert encode_oss_callback(params) == expected


class TestHmacSha256:
    def test_matches_reference(self):
        key = b"secret"
        data = "hello"
        expected = hmac.new(key, data.encode(), hashlib.sha256).digest()
        assert hmacsha256(key, data) == expected

    def test_returns_bytes(self):
        assert isinstance(hmacsha256(b"k", "d"), bytes)
