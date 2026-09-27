"""TokenService 会话撤销的单元测试。

登出只提交 access_token，必须能凭会话 id 反查出配对的 refresh_token 一并撤销；
但撤销范围不能扩大到同一用户的其他会话（多端登录）。
"""
from datetime import datetime, timedelta, timezone

from app.entity.non_persistent.token_details import TokenDetails
from app.entity.persistent.user import User
from app.repository.token_store import TokenStore
from app.service.token_service import TokenService, USER_MAX_LOGIN_LIMIT

ONE_HOUR = timedelta(seconds=3600)


def _make_service() -> TokenService:
    # 每个用例独立的存储，避免污染全局 token_repository 单例
    return TokenService(TokenStore())


def _fake_user(user_id: int) -> User:
    """仅用于签发令牌，不需要落库"""
    return User(id=user_id, user_name=f"user{user_id}", email=None, hashed_password="x",
                created_at=datetime.now(timezone.utc))


def _store(service: TokenService, key: str, *, user_id: int, session_id: str | None, is_refresh: bool = False):
    now = datetime.now(timezone.utc)
    service.add_token(
        token=key,
        value={"user_id": user_id, "session_id": session_id},
        user_id=user_id,
        expire=ONE_HOUR,
        is_refresh=is_refresh,
        created_at=now,
        session_id=session_id
    )


class TestRevokeTokenSession:
    def test_revokes_both_tokens_of_the_session(self):
        service = _make_service()
        _store(service, "access-a", user_id=1, session_id="s1")
        _store(service, "refresh-a", user_id=1, session_id="s1", is_refresh=True)

        revoked = service.revoke_token_session(service.get_token("access-a"))

        assert sorted(revoked) == ["access-a", "refresh-a"]
        assert service.get_token("access-a") is None
        assert service.get_token("refresh-a") is None

    def test_keeps_other_sessions(self):
        service = _make_service()
        _store(service, "access-a", user_id=1, session_id="s1")
        _store(service, "refresh-a", user_id=1, session_id="s1", is_refresh=True)
        _store(service, "access-b", user_id=1, session_id="s2")
        _store(service, "refresh-b", user_id=1, session_id="s2", is_refresh=True)

        service.revoke_token_session(service.get_token("access-a"))

        assert service.get_token("access-b") is not None
        assert service.get_token("refresh-b") is not None

    def test_keeps_same_session_id_of_other_user(self):
        """会话 id 撞车也不能跨用户撤销"""
        service = _make_service()
        _store(service, "access-1", user_id=1, session_id="s1")
        _store(service, "access-2", user_id=2, session_id="s1")

        service.revoke_token_session(service.get_token("access-1"))

        assert service.get_token("access-1") is None
        assert service.get_token("access-2") is not None

    def test_legacy_token_without_session_id_revokes_only_itself(self):
        service = _make_service()
        _store(service, "access-legacy", user_id=1, session_id=None)
        _store(service, "access-new", user_id=1, session_id="s1")

        revoked = service.revoke_token_session(service.get_token("access-legacy"))

        assert revoked == ["access-legacy"]
        assert service.get_token("access-legacy") is None
        assert service.get_token("access-new") is not None

    def test_revoking_refresh_token_revokes_its_access_token(self):
        """反向也成立：用 refresh_token 注销会话时 access_token 同步失效"""
        service = _make_service()
        _store(service, "access-a", user_id=1, session_id="s1")
        _store(service, "refresh-a", user_id=1, session_id="s1", is_refresh=True)

        service.revoke_token_session(service.get_token("refresh-a"))

        assert service.get_token("access-a") is None
        assert service.get_token("refresh-a") is None


class TestTokenDetailsSessionId:
    def test_session_id_defaults_to_none(self):
        now = datetime.now(timezone.utc)
        detail = TokenDetails(
            user_id=1, key="k", value={}, expiry=now + ONE_HOUR, is_refresh=False, created_at=now
        )

        assert detail.session_id is None


class TestLoginLimit:
    def test_exceeding_limit_revokes_earliest_session_atomically(self):
        """会话数超限时吊销的是最早会话整体，不能让 refresh_token 留下来复活会话"""
        service = _make_service()
        user = _fake_user(user_id=1)

        for _ in range(USER_MAX_LOGIN_LIMIT + 1):
            service.create_token_pairs_and_store(user)

        assert service.get_user_login_count(user.id) == USER_MAX_LOGIN_LIMIT
        # 每个会话的 access / refresh 同生共死：总数恰好是 2 * 上限
        assert len(service.get_user_tokens_details(user.id)) == USER_MAX_LOGIN_LIMIT * 2

        sessions = {detail.session_id for detail in service.get_user_tokens_details(user.id)}
        assert None not in sessions
        assert len(sessions) == USER_MAX_LOGIN_LIMIT

    def test_sessions_are_distinct(self):
        service = _make_service()
        user = _fake_user(user_id=1)

        first = service.create_token_pairs_and_store(user)
        second = service.create_token_pairs_and_store(user)

        first_session = service.get_token(first.access_token).session_id
        second_session = service.get_token(second.access_token).session_id
        assert first_session is not None
        assert first_session != second_session
        # 同一会话的 refresh_token 与 access_token 共享会话 id
        assert service.get_token(first.refresh_token).session_id == first_session
