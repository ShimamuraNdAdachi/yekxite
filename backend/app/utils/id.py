from hashids import Hashids

from app.core.config import Config
from app.exception.errors import IdInvalidException

ID_SECRET_SALT = Config.ID_SECRET_SALT

# 这里的 salt 是“秘钥”，min_length 是生成 ID 的最小长度
hashids = Hashids(salt=ID_SECRET_SALT, min_length=8)


def encode_id(original_id):
    return hashids.encode(original_id)


def decode_id(encrypted_id):
    decoded = hashids.decode(encrypted_id)
    return decoded[0] if decoded else None


def decode_id_or_raise(
        encoded_id: str,
        exception_cls=IdInvalidException,
):
    decoded_id = decode_id(encoded_id)

    if decoded_id is None:
        raise exception_cls(actual_id=encoded_id)

    return decoded_id
