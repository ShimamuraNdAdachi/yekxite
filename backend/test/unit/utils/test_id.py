import pytest

from app.utils.id import encode_id, decode_id, decode_id_or_raise
from app.exception.errors import IdInvalidException


class TestId:
    def test_encode_returns_string(self):
        assert isinstance(encode_id(1), str)

    def test_encode_min_length(self):
        assert len(encode_id(1)) >= 8

    @pytest.mark.parametrize("value", [1, 42, 123456])
    def test_roundtrip(self, value):
        assert decode_id(encode_id(value)) == value

    def test_decode_invalid_returns_none(self):
        assert decode_id("invalid-id") is None

    def test_decode_id_or_raise_valid(self):
        assert decode_id_or_raise(encode_id(7)) == 7

    def test_decode_id_or_raise_invalid(self):
        with pytest.raises(IdInvalidException):
            decode_id_or_raise("invalid-id")
