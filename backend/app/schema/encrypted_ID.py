from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema
from typing import Any, Annotated

from app.utils.id import encode_id, decode_id
from app.exception.errors import IdInvalidException


class EncryptedID:
    """入参校验：只接受加密字符串，解密为内部 int。拒绝原始 int。"""

    @classmethod
    def __get_pydantic_core_schema__(
            cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        def validate(v: Any) -> int:
            if not isinstance(v, str):
                raise IdInvalidException(actual_id=v)
            result = decode_id(v)
            if result is None:
                raise IdInvalidException(actual_id=v)
            return result

        return core_schema.json_or_python_schema(
            python_schema=core_schema.no_info_plain_validator_function(validate),
            json_schema=core_schema.no_info_plain_validator_function(validate),
        )


class EncryptedIDOut:
    """出参序列化：接受内部 int，序列化为加密字符串。"""

    @classmethod
    def __get_pydantic_core_schema__(
            cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        def validate(v: Any) -> int:
            if not isinstance(v, int):
                raise ValueError("SecretIDOut must be an int")
            return v

        def serialize(v: int) -> str:
            return encode_id(v)

        return core_schema.json_or_python_schema(
            python_schema=core_schema.no_info_plain_validator_function(validate),
            json_schema=core_schema.no_info_plain_validator_function(validate),
            serialization=core_schema.plain_serializer_function_ser_schema(serialize),
        )


SecretID = Annotated[int, EncryptedID]
SecretIDOut = Annotated[int, EncryptedIDOut]
