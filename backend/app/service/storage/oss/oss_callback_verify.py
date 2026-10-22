import base64
import hashlib
from urllib.parse import unquote, urlparse

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from fastapi import HTTPException, Request, status

from app.core.config import Config
from app.core.logger import security_logger
from app.utils.ip import get_real_ip

public_key_hosts = Config.oss.public_key_hosts

# 模块级缓存：OssService.verify_callback 每次回调都会新建 OssCallbackVerifier，
# 缓存若挂在实例上则永远为空，等于每次回调都同步下载一次公钥。
_PUBLIC_KEY_CACHE: dict[str, bytes] = {}


def clear_public_key_cache() -> None:
    """清空公钥缓存（测试用）。"""
    _PUBLIC_KEY_CACHE.clear()


_B64_ALPHABET = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
)


class _CallbackSignatureError(HTTPException):
    """验签不通过：附带验签输入，仅供日志定位是哪一段对不上。"""

    def __init__(
        self,
        auth_string: bytes,
        pub_key_url: str,
        raw_authorization: str,
        signature: bytes,
        public_key_pem: bytes,
    ) -> None:
        super().__init__(
            status.HTTP_403_FORBIDDEN,
            "Invalid OSS callback signature",
        )
        self.auth_string = auth_string
        self.pub_key_url = pub_key_url
        self.raw_authorization = raw_authorization
        self.signature = signature
        self.public_key_pem = public_key_pem


def _log_rejection(request: Request, exc: HTTPException) -> None:
    """验签失败留痕：访问日志只有状态码，无法区分「缺头 / 公钥异常 / 验签失败」。

    只记录关键请求头是否存在，不记录 Authorization 的值：回调签名虽不保密，
    但完整记录会把安全日志变成可重放请求的样本库。
    """
    headers = request.headers
    message = (
        f"OSS callback rejected | path={request.url.path}"
        f" | ip={get_real_ip(request)}"
        f" | status={exc.status_code}"
        f" | reason={exc.detail}"
        f" | has_authorization={bool(headers.get('authorization'))}"
        f" | has_pub_key_url={bool(headers.get('x-oss-pub-key-url'))}"
    )

    if isinstance(exc, _CallbackSignatureError):
        # 签名原文 = path[?query]\nbody，任一段被反向代理改写都会验不过；
        # 记录长度与摘要 + body 前缀，便于和 OSS 实际发送的内容逐段比对。
        auth_path, _, auth_body = exc.auth_string.partition(b"\n")
        # 2048 位 RSA 签名为 256 字节；长度对不上或出现字母表外字符，
        # 说明 Authorization 头在传输途中被截断/改写。
        unexpected = "".join(sorted({
            char for char in exc.raw_authorization if char not in _B64_ALPHABET
        }))
        message += (
            f" | pub_key_url={exc.pub_key_url}"
            f" | pub_key_sha256={hashlib.sha256(exc.public_key_pem).hexdigest()}"
            f" | auth_path={auth_path.decode('utf-8', 'replace')}"
            f" | auth_body_len={len(auth_body)}"
            f" | auth_body_md5={hashlib.md5(auth_body).hexdigest()}"
            f" | auth_body_prefix={auth_body[:200]!r}"
            f" | authorization_len={len(exc.raw_authorization)}"
            f" | signature_len={len(exc.signature)}"
            f" | unexpected_in_authorization={unexpected!r}"
        )

    security_logger.warning(message)


class OssCallbackVerifier:

    def __init__(self) -> None:
        # 本次验签实际使用的公钥 PEM，仅用于失败时记录指纹
        self._public_key_pem: bytes | None = None

    async def verify(self, request) -> None:
        """
            验证 OSS Callback 请求。

            验证内容：
            1. Authorization 是否存在
            2. x-oss-pub-key-url 是否存在
            3. pub-key-url 是否属于阿里云官方域名
            4. 下载（或读取缓存）OSS 公钥
            5. 构造待验签字符串
            6. RSA-MD5 验签

            验证失败记录 security 日志（含具体原因）后抛出 HTTPException(403)。
        """
        try:
            await self._verify(request)
        except HTTPException as exc:
            _log_rejection(request, exc)
            raise

    async def _verify(self, request) -> None:
        authorization = request.headers.get("authorization")
        pub_key_url = request.headers.get("x-oss-pub-key-url")

        if not authorization:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Missing Authorization header",
            )

        if not pub_key_url:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Missing x-oss-pub-key-url header",
            )

        public_key_url = self._decode_pub_key_url(pub_key_url)

        public_key = await self._load_public_key(public_key_url)

        auth_string = await self._build_auth_string(request)

        signature = base64.b64decode(authorization)

        try:
            # 传原文：cryptography 对 RSA 的 verify 会按 algorithm 自行做摘要，
            # 传 md5(auth_string).digest() 等于哈希两次，任何真实回调都验不过。
            public_key.verify(
                signature,
                auth_string,
                padding.PKCS1v15(),
                hashes.MD5(),
            )
        except InvalidSignature:
            raise _CallbackSignatureError(
                auth_string,
                public_key_url,
                authorization,
                signature,
                self._public_key_pem,
            )

    def _decode_pub_key_url(self, encoded: str) -> str:
        """
        Base64 解码公钥地址，校验域名，并归一化为 HTTPS 下载地址。

        公钥地址来自未参与签名的请求头，允许 OSS 官方的 http 形式（OSS 实际
        下发的就是 http://gosspublic.alicdn.com/...），但下载时必须强制 HTTPS，
        否则中间人可替换公钥并伪造任意回调签名。
        """

        try:
            url = base64.b64decode(encoded).decode()
        except Exception:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Invalid public key url",
            )

        parsed = urlparse(url)

        # OSS 实际下发的是 http://gosspublic.alicdn.com/...（官方文档示例亦然）。
        # 允许该形式，但下载时强制升级 HTTPS，避免公钥被中间人替换。
        if parsed.scheme not in ("http", "https"):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Invalid public key protocol",
            )

        if parsed.hostname not in public_key_hosts:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Invalid public key host",
            )

        if parsed.scheme == "http":
            url = parsed._replace(scheme="https").geturl()

        return url

    async def _load_public_key(self, url: str):
        """
        下载（或读取缓存）OSS 公钥，解析为公钥对象。

        缓存跨请求复用（模块级），避免每次回调都发起一次 HTTPS 请求。
        PEM 解析失败按验签失败处理（403），不要把 ValueError 漏成 500。
        """

        pem = _PUBLIC_KEY_CACHE.get(url)
        if pem is None:
            async with httpx.AsyncClient(timeout=5, follow_redirects=False) as client:
                resp = await client.get(url)

            if resp.status_code != 200:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN,
                    "Cannot download OSS public key",
                )

            pem = resp.content
            _PUBLIC_KEY_CACHE[url] = pem

        self._public_key_pem = pem

        try:
            return serialization.load_pem_public_key(pem)
        except (ValueError, TypeError):
            # 内容不是合法 PEM（或被中间人替换）：按非法公钥拒绝，而不是抛 500
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Invalid OSS public key",
            )

    @staticmethod
    async def _build_auth_string(request: Request) -> bytes:
        """
        OSS 官方要求：

        path[?query]
        + "\\n"
        + body
        """

        raw_path = request.scope["raw_path"].decode("utf-8")

        query = request.scope.get("query_string", b"")
        if query:
            raw_path += "?" + query.decode("utf-8")

        if "?" in raw_path:
            path, query = raw_path.split("?", 1)
            path = unquote(path) + "?" + query
        else:
            path = raw_path

        body = await request.body()

        return path.encode("utf-8") + b"\n" + body
