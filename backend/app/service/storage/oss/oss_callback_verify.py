import base64
import hashlib
from urllib.parse import urlparse, unquote

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from fastapi import HTTPException, Request, status

from app.core.config import Config

public_key_hosts = Config.oss.public_key_hosts

# 模块级缓存：OssService.verify_callback 每次回调都会新建 OssCallbackVerifier，
# 缓存若挂在实例上则永远为空，等于每次回调都同步下载一次公钥。
_PUBLIC_KEY_CACHE: dict[str, bytes] = {}


def clear_public_key_cache() -> None:
    """清空公钥缓存（测试用）。"""
    _PUBLIC_KEY_CACHE.clear()


class OssCallbackVerifier:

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

            验证失败抛出 Exception。
        """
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
            public_key.verify(
                signature,
                hashlib.md5(auth_string).digest(),
                padding.PKCS1v15(),
                hashes.MD5(),
            )
        except InvalidSignature:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Invalid OSS callback signature",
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
