from types import SimpleNamespace

from app.utils.ip import get_real_ip


class TestGetRealIp:
    def test_x_forwarded_for_first_ip(self):
        request = SimpleNamespace(
            headers={"X-Forwarded-For": "1.2.3.4, 5.6.7.8"},
            client=SimpleNamespace(host="10.0.0.1"),
        )
        assert get_real_ip(request) == "1.2.3.4"

    def test_no_proxy_uses_client_host(self):
        request = SimpleNamespace(
            headers={},
            client=SimpleNamespace(host="10.0.0.1"),
        )
        assert get_real_ip(request) == "10.0.0.1"

    def test_x_forwarded_for_trims_whitespace(self):
        request = SimpleNamespace(
            headers={"X-Forwarded-For": "  9.9.9.9 , 8.8.8.8"},
            client=SimpleNamespace(host="10.0.0.1"),
        )
        assert get_real_ip(request) == "9.9.9.9"
