"""内存 Repository 的过期清理与封装性测试。

TokenService 通过 get_all_items() 统计登录数并挑选"最早 token"，
若该接口不过滤过期项，过期 token 会被计入甚至被拿来吊销。
"""
from app.repository.repository import Repository


class _Item:
    """Repository 泛型只要求元素实现 is_expired()。"""

    def __init__(self, expired: bool):
        self._expired = expired

    def is_expired(self) -> bool:
        return self._expired


class TestExpiryFiltering:
    def test_get_all_items_filters_expired(self):
        repo = Repository()
        repo._store["live"] = _Item(expired=False)
        repo._store["dead"] = _Item(expired=True)

        items = repo.get_all_items()

        assert items == [repo._store["live"]]
        assert "dead" not in repo._store

    def test_get_returns_none_for_expired(self):
        repo = Repository()
        repo._store["dead"] = _Item(expired=True)

        assert repo.get("dead") is None
        assert "dead" not in repo._store

    def test_clean_expires_returns_removed_count(self):
        repo = Repository()
        repo._store["a"] = _Item(expired=True)
        repo._store["b"] = _Item(expired=True)
        repo._store["c"] = _Item(expired=False)

        assert repo.clean_expires() == 2
        assert list(repo._store.keys()) == ["c"]


class TestEncapsulation:
    def test_get_all_returns_a_copy(self):
        repo = Repository()
        repo._store["k"] = _Item(expired=False)

        snapshot = repo.get_all()
        snapshot["injected"] = _Item(expired=False)

        assert "injected" not in repo._store, "get_all leaked the internal dict"

    def test_delete_many_ignores_missing_keys(self):
        repo = Repository()
        repo._store["a"] = _Item(expired=False)

        repo.delete_many(["a", "not-there"])

        assert repo.get_all_items() == []
