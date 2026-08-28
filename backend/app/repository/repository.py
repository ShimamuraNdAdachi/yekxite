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

    def get_all(self) -> dict[str, Value]:
        self.clean_expires()
        return self._store

    def get_all_items(self) -> list[Value]:
        return list(self._store.values())

    def clean_expires(self) -> int:
        expires = [item for item in self._store.items() if item[1].is_expired()]
        for expired in expires:
            self.delete(expired[0])
        return len(expires)
