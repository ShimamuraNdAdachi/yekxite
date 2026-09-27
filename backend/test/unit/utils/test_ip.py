from types import SimpleNamespace

import pytest

from app.core.config import Config
from app.utils.ip import get_real_ip


def _request(peer: str | None, forwarded: str | None = None):
    headers = {} if forwarded is None else {"X-Forwarded-For": forwarded}
    client = None if peer is None else SimpleNamespace(host=peer)
    return SimpleNamespace(headers=headers, client=client)


@pytest.fixture
def set_trusted_proxies(monkeypatch):
    """覆盖 app.trusted_proxies 白名单；不调用时保持配置默认值。"""

    def _set(*entries: str):
        monkeypatch.setattr(Config.app, "trusted_proxies", list(entries))

    return _set


class TestGetRealIp:
    def test_forwarded_header_ignored_when_peer_untrusted(self, set_trusted_proxies):
        # 回归：客户端伪造 X-Forwarded-For 不得覆盖直连对端地址
        set_trusted_proxies()
        assert get_real_ip(_request("203.0.113.9", "1.2.3.4")) == "203.0.113.9"

    def test_forwarded_header_ignored_when_peer_outside_trusted_cidr(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.0/8")
        assert get_real_ip(_request("203.0.113.9", "1.2.3.4")) == "203.0.113.9"

    def test_trusted_proxy_uses_forwarded_ip(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request("10.0.0.1", "1.2.3.4")) == "1.2.3.4"

    def test_spoofed_leftmost_entry_is_discarded(self, set_trusted_proxies):
        # 最左值是客户端伪造的，真实客户端由代理追加在右侧
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request("10.0.0.1", "6.6.6.6, 1.2.3.4")) == "1.2.3.4"

    def test_chained_trusted_proxies(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1", "10.0.0.2")
        assert get_real_ip(_request("10.0.0.2", "1.2.3.4, 10.0.0.1")) == "1.2.3.4"

    def test_cidr_trusted_proxy(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.0/8")
        assert get_real_ip(_request("10.1.2.3", "1.2.3.4")) == "1.2.3.4"

    def test_ipv6_forwarded_ip(self, set_trusted_proxies):
        set_trusted_proxies("2001:db8::1")
        assert get_real_ip(_request("2001:db8::1", "2001:db8::2")) == "2001:db8::2"

    def test_no_forwarded_header_returns_peer(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request("10.0.0.1")) == "10.0.0.1"

    def test_forwarded_header_trims_whitespace(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request("10.0.0.1", "  9.9.9.9 ,   8.8.8.8  ")) == "8.8.8.8"

    def test_malformed_chain_falls_back_to_peer(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request("10.0.0.1", "not-an-ip")) == "10.0.0.1"

    def test_all_entries_trusted_falls_back_to_peer(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1", "10.0.0.2")
        assert get_real_ip(_request("10.0.0.1", "10.0.0.2")) == "10.0.0.1"

    def test_missing_client_returns_unknown(self, set_trusted_proxies):
        set_trusted_proxies("10.0.0.1")
        assert get_real_ip(_request(None, "1.2.3.4")) == "unknown"
