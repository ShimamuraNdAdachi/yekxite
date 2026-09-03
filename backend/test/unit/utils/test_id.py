import pytest
from pydantic import BaseModel, validate_call

from app.utils.id import encode_id, decode_id, decode_id_or_raise
from app.schema.encrypted_ID import SecretID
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


class _SecretIDModel(BaseModel):
    id: SecretID
    name: str


@validate_call
def _echo_secret_id(secret_id: SecretID) -> int:
    return secret_id


class TestSecretIDInModel:
    """SecretID 用在 Pydantic 模型字段中（schema 场景）的自动加解密"""

    def test_decodes_encrypted_str(self):
        model = _SecretIDModel(id=encode_id(42), name="x")
        assert model.id == 42

    def test_passes_through_int(self):
        model = _SecretIDModel(id=42, name="x")
        assert model.id == 42

    def test_serializes_int_to_encrypted_str(self):
        model = _SecretIDModel(id=42, name="x")
        dumped = model.model_dump(mode="json")
        assert dumped["id"] == encode_id(42)
        assert isinstance(dumped["id"], str)

    def test_invalid_str_raises(self):
        with pytest.raises(IdInvalidException):
            _SecretIDModel(id="invalid-id", name="x")


class TestSecretIDInFunctionParam:
    """SecretID 用在函数参数标记中（API 路径/查询参数场景）的自动解密"""

    def test_decodes_encrypted_str(self):
        assert _echo_secret_id(encode_id(7)) == 7

    def test_passes_through_int(self):
        assert _echo_secret_id(7) == 7

    def test_invalid_str_raises(self):
        with pytest.raises(IdInvalidException):
            _echo_secret_id("invalid-id")
