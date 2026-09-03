from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema
from typing import Any, Annotated

from app.utils.id import encode_id, decode_id
from app.exception.errors import IdInvalidException


class EncryptedID:
    @classmethod
    def __get_pydantic_core_schema__(
            cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        # 验证逻辑：接受加密串或原始 int -> 原始 int（内部存储）
        def validate(v: Any) -> int:
            if isinstance(v, int):
                return v
            if isinstance(v, str):
                result = decode_id(v)
                if result is None:
                    raise IdInvalidException(actual_id=v)
                return result
            raise ValueError("EncryptedID must be str (encrypted) or int")

        # 序列化逻辑：原始int -> 加密字符串（仅输出时调用一次）
        def serialize(v: int) -> str:
            return encode_id(v)

        return core_schema.json_or_python_schema(
            python_schema=core_schema.no_info_plain_validator_function(validate),
            json_schema=core_schema.no_info_plain_validator_function(validate),
            serialization=core_schema.plain_serializer_function_ser_schema(serialize),
        )


SecretID = Annotated[int, EncryptedID]
