from typing import Generic, TypeVar

Key = TypeVar("Key")
Value = TypeVar("Value")


class BaseRepository:
    pass


class Repository(BaseRepository, Generic[Key, Value]):
    """仅负责内存数据的物理存取"""

    def __init__(self):
        self._store: dict[Key, Value] = {}

    def save(self, key: Key, value: Value):
        self.clean_expires()
        self._store[key] = value

    def get(self, key: Key) -> Value | None:
        self.clean_expires()
        return self._store.get(key)

    def delete(self, key: Key):
        if key in self._store:
            del self._store[key]

    def delete_many(self, keys: list[Key]):
        self.clean_expires()
        for key in keys:
            self.delete(key)

    def get_all(self) -> dict[Key, Value]:
        """返回当前有效数据的一份浅拷贝，避免调用方直接改写内部存储。"""
        self.clean_expires()
        return dict(self._store)

    def get_all_items(self) -> list[Value]:
        # 与其它读取一致先清理过期项：否则过期 token 会被计入登录数、
        # 甚至被选为"最早 token"去吊销。
        self.clean_expires()
        return list(self._store.values())

    def clean_expires(self) -> int:
        expires = [key for key, item in self._store.items() if item.is_expired()]
        for key in expires:
            self.delete(key)
        return len(expires)
