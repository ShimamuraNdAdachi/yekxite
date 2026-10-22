"""OSS 回调验签的测试，聚焦公钥缓存与错误码。

OssService.verify_callback 每次回调都新建 OssCallbackVerifier，
因此公钥缓存必须挂在模块级，否则等于每次回调都同步下载一次公钥。
"""
import asyncio
import base64
import hashlib

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi import HTTPException
from starlette.requests import Request

from app.core.config import Config
from app.service.storage.oss import oss_callback_verify as module


@pytest.fixture(autouse=True)
def _clean_public_key_cache():
    """每个用例前后都清空缓存，避免用例间互相污染。"""
    module.clear_public_key_cache()
    yield
    module.clear_public_key_cache()


@pytest.fixture
def set_trusted_proxies(monkeypatch):
    """覆盖 app.trusted_proxies 白名单；默认空表示不信任任何转发头。"""

    def _set(*entries: str):
        monkeypatch.setattr(Config.app, "trusted_proxies", list(entries))

    return _set


def _generate_pem() -> bytes:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )


class TestCacheIsCrossRequest:
    def test_new_instances_share_the_module_cache(self):
        """再现 OssService.verify_callback 每次都新建实例的行为。"""
        url = "https://gosspublic.aliyuncs.com/callback_pub_key.pem"
        module._PUBLIC_KEY_CACHE[url] = b"cached-pem"

        first = module.OssCallbackVerifier()
        second = module.OssCallbackVerifier()

        assert first is not second
        assert module._PUBLIC_KEY_CACHE.get(url) == b"cached-pem"

    def test_cached_key_is_used_without_downloading(self):
        """核心断言：缓存命中时不得发起 HTTP 请求。

        用一个不存在的域名作为 key URL —— 一旦真的去下载就会失败，
        因此"能返回公钥"只可能来自缓存读取。
        """
        url = "https://cache-probe.invalid/should-never-be-fetched.pem"
        module._PUBLIC_KEY_CACHE[url] = _generate_pem()

        public_key = asyncio.run(module.OssCallbackVerifier()._load_public_key(url))
        assert public_key is not None


class TestBadPublicKey:
    def test_bad_pem_rejected_as_403_not_500(self):
        url = "https://gosspublic.aliyuncs.com/broken.pem"
        module._PUBLIC_KEY_CACHE[url] = b"not-a-valid-pem"

        with pytest.raises(HTTPException) as excinfo:
            asyncio.run(module.OssCallbackVerifier()._load_public_key(url))
        assert excinfo.value.status_code == 403


def _encode_url(url: str) -> str:
    return base64.b64encode(url.encode()).decode()


def _make_request(headers: dict[str, str], body: bytes = b"") -> Request:
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return Request({
        "type": "http",
        "method": "POST",
        "path": "/api/v1/callback",
        "raw_path": b"/api/v1/callback",
        "query_string": b"",
        "root_path": "",
        "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
        "client": ("127.0.0.1", 4567),
        "scheme": "http",
        "server": ("testserver", 80),
    }, receive)


class TestDecodePublicKeyUrl:
    def test_accepts_https_aliyun_host(self):
        url = "https://gosspublic.aliyuncs.com/callback_pub_key.pem"
        assert module.OssCallbackVerifier()._decode_pub_key_url(_encode_url(url)) == url

    def test_upgrades_http_aliyun_url_to_https(self):
        """回归：OSS 实际下发 http://gosspublic.alicdn.com/...。

        允许 http 形式，但下载必须升级为 HTTPS：公钥地址头不参与签名，
        明文下载会让中间人替换公钥并伪造回调签名。
        """
        url = "http://gosspublic.alicdn.com/callback_pub_key_v1.pem"
        assert (
            module.OssCallbackVerifier()._decode_pub_key_url(_encode_url(url))
            == "https://gosspublic.alicdn.com/callback_pub_key_v1.pem"
        )

    @pytest.mark.parametrize(
        "url",
        [
            pytest.param("https://evil.example.com/callback_pub_key.pem", id="untrusted-host"),
            pytest.param("ftp://gosspublic.alicdn.com/callback_pub_key.pem", id="unsupported-scheme"),
        ],
    )
    def test_rejects_untrusted_url(self, url):
        with pytest.raises(HTTPException) as excinfo:
            module.OssCallbackVerifier()._decode_pub_key_url(_encode_url(url))
        assert excinfo.value.status_code == 403


class _RecordingLogger:
    def __init__(self):
        self.messages: list[str] = []

    def warning(self, message: str) -> None:
        self.messages.append(message)


class TestRejectionIsLogged:
    """访问日志只有状态码，看不出 403 到底是缺头、公钥异常还是验签失败。"""

    def test_missing_headers_are_logged_with_reason(self, monkeypatch):
        recorder = _RecordingLogger()
        monkeypatch.setattr(module, "security_logger", recorder)

        with pytest.raises(HTTPException):
            asyncio.run(module.OssCallbackVerifier().verify(_make_request({})))

        assert len(recorder.messages) == 1
        message = recorder.messages[0]
        assert "OSS callback rejected" in message
        assert "/api/v1/callback" in message
        assert "Missing Authorization header" in message
        assert "has_authorization=False" in message
        assert "has_pub_key_url=False" in message

    def test_header_presence_is_reported_when_present(self, monkeypatch):
        """有头但被拒（如公钥域名非法）时，日志要能证明头确实到达了后端。"""
        recorder = _RecordingLogger()
        monkeypatch.setattr(module, "security_logger", recorder)

        request = _make_request({
            "authorization": "signature",
            "x-oss-pub-key-url": _encode_url("https://evil.example.com/k.pem"),
        })
        with pytest.raises(HTTPException):
            asyncio.run(module.OssCallbackVerifier().verify(request))

        message = recorder.messages[0]
        assert "Invalid public key host" in message
        assert "has_authorization=True" in message
        assert "has_pub_key_url=True" in message

    def test_signature_mismatch_logs_signing_input(self, monkeypatch):
        """验签失败时必须暴露 path 与 body 的原文指纹，否则无法判断是代理改写了哪一段。"""
        url = "https://gosspublic.aliyuncs.com/callback_pub_key.pem"
        module._PUBLIC_KEY_CACHE[url] = _generate_pem()

        recorder = _RecordingLogger()
        monkeypatch.setattr(module, "security_logger", recorder)

        body = b"bucket=b&object=k&etag=e&size=1&md5="
        signature = b"not-a-valid-signature"
        authorization = base64.b64encode(signature).decode()
        request = _make_request(
            {
                "authorization": authorization,
                "x-oss-pub-key-url": _encode_url(url),
            },
            body=body,
        )
        with pytest.raises(HTTPException):
            asyncio.run(module.OssCallbackVerifier().verify(request))

        message = recorder.messages[0]
        assert "Invalid OSS callback signature" in message
        assert f"pub_key_url={url}" in message
        assert f"pub_key_sha256={hashlib.sha256(module._PUBLIC_KEY_CACHE[url]).hexdigest()}" in message
        assert "auth_path=/api/v1/callback" in message
        assert f"auth_body_len={len(body)}" in message
        assert "auth_body_prefix=b'bucket=b&object=k" in message
        assert f"authorization_len={len(authorization)}" in message
        assert f"signature_len={len(signature)}" in message
        assert "unexpected_in_authorization=''" in message

    def test_mangled_authorization_is_visible_in_log(self, monkeypatch):
        """代理把签名里的 '+' 改成空格等情况：base64 解码会静默丢字符，日志要能看出来。"""
        url = "https://gosspublic.aliyuncs.com/callback_pub_key.pem"
        module._PUBLIC_KEY_CACHE[url] = _generate_pem()

        recorder = _RecordingLogger()
        monkeypatch.setattr(module, "security_logger", recorder)

        request = _make_request({
            "authorization": "AAAA BBBB",
            "x-oss-pub-key-url": _encode_url(url),
        })
        with pytest.raises(HTTPException):
            asyncio.run(module.OssCallbackVerifier().verify(request))

        message = recorder.messages[0]
        # b64decode 默认会静默丢弃字母表外字符，签名因此变短——日志需要暴露这一点
        assert "unexpected_in_authorization=' '" in message
        assert "authorization_len=9" in message
        assert f"signature_len={len(base64.b64decode('AAAA BBBB'))}" in message


class TestSignatureVerification:
    """回归：cryptography 的 RSA verify 接收原文，内部按 algorithm 自行摘要。

    此前代码传的是 md5(auth_string).digest()，等于哈希两次，任何真实 OSS 回调都验不过。
    """

    URL = "https://gosspublic.alicdn.com/callback_pub_key_v1.pem"
    # 回调 body 用占位数据，形状与 OSS 实际下发的 form-urlencoded 一致
    BODY = b"bucket=test-bucket&object=user%2F1%2Fa.bin&etag=E1&size=1024&md5=AA%3D%3D"
    TAMPERED_BODY = b"bucket=test-bucket&object=user%2F1%2Fa.bin&etag=E1&size=999&md5=AA%3D%3D"

    @pytest.fixture
    def private_key(self) -> rsa.RSAPrivateKey:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        module._PUBLIC_KEY_CACHE[self.URL] = key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return key

    def _request_signed_with(self, private_key, auth_string: bytes, body: bytes) -> Request:
        signature = private_key.sign(auth_string, padding.PKCS1v15(), hashes.MD5())
        return _make_request(
            {
                "authorization": base64.b64encode(signature).decode(),
                "x-oss-pub-key-url": _encode_url(self.URL),
            },
            body=body,
        )

    def test_valid_md5_signature_passes(self, private_key):
        request = self._request_signed_with(
            private_key, b"/api/v1/callback\n" + self.BODY, self.BODY
        )
        asyncio.run(module.OssCallbackVerifier().verify(request))

    def test_tampered_body_is_rejected(self, private_key):
        request = self._request_signed_with(
            private_key, b"/api/v1/callback\n" + self.BODY, self.TAMPERED_BODY
        )
        with pytest.raises(HTTPException) as excinfo:
            asyncio.run(module.OssCallbackVerifier().verify(request))
        assert excinfo.value.status_code == 403

    def test_tampered_path_is_rejected(self, private_key):
        request = self._request_signed_with(
            private_key, b"/api/v1/callback\n" + self.BODY, self.BODY
        )
        request.scope["raw_path"] = b"/api/v1/callback/evil"
        with pytest.raises(HTTPException) as excinfo:
            asyncio.run(module.OssCallbackVerifier().verify(request))
        assert excinfo.value.status_code == 403

    @pytest.mark.parametrize(
        "trusted_proxies",
        [
            pytest.param((), id="no-whitelist"),
            # 203.0.113.0/24 是 RFC 5737 保留的文档地址段，避免写入真实代理 IP
            pytest.param(("203.0.113.10",), id="proxy-ip-whitelisted"),
        ],
    )
    def test_verification_is_independent_of_trusted_proxies(
        self, private_key, set_trusted_proxies, trusted_proxies
    ):
        """回归：把穿透代理的 IP 从白名单里去掉，只影响日志里的来源地址，不影响验签。

        trusted_proxies 仅决定是否采信 X-Forwarded-For，不参与签名校验，
        因此空白名单下带转发头的合法回调仍应通过。
        """
        set_trusted_proxies(*trusted_proxies)
        request = self._request_signed_with(
            private_key, b"/api/v1/callback\n" + self.BODY, self.BODY
        )
        request.scope["headers"].append((b"x-forwarded-for", b"203.0.113.9"))

        asyncio.run(module.OssCallbackVerifier().verify(request))

    def test_rejection_logging_works_without_trusted_proxies(
        self, private_key, set_trusted_proxies, monkeypatch
    ):
        """去掉白名单后验签失败仍能正常记录，且不采信伪造的 X-Forwarded-For。"""
        set_trusted_proxies()
        recorder = _RecordingLogger()
        monkeypatch.setattr(module, "security_logger", recorder)

        request = self._request_signed_with(
            private_key, b"/api/v1/callback\n" + self.BODY, self.TAMPERED_BODY
        )
        request.scope["headers"].append((b"x-forwarded-for", b"198.51.100.7"))

        with pytest.raises(HTTPException):
            asyncio.run(module.OssCallbackVerifier().verify(request))

        message = recorder.messages[0]
        assert "reason=Invalid OSS callback signature" in message
        assert "ip=127.0.0.1" in message
