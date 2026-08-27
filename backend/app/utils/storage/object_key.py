import uuid

from app.enum.storage_scene import UploadScene


class ObjectKeyBuilder:
    """object_key 构造/解析器：统一维护 key 格式，便于扩展"""

    PREFIX = "user"
    SEPARATOR = "/"

    @classmethod
    def build(cls, *, user_id: int, scene: UploadScene) -> str:
        return cls.SEPARATOR.join([cls.PREFIX, str(user_id), scene.value, uuid.uuid4().hex])

    @classmethod
    def parse(cls, object_key: str) -> tuple[str, str, str]:
        parts = object_key.split(cls.SEPARATOR)
        if len(parts) != 4 or parts[0] != cls.PREFIX:
            raise ValueError(f"Invalid object key: {object_key}")
        return parts[1], parts[2], parts[3]
