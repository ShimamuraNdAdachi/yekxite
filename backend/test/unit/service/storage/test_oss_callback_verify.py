"""OSS 回调验签的测试，聚焦公钥缓存与错误码。

OssService.verify_callback 每次回调都新建 OssCallbackVerifier，
因此公钥缓存必须挂在模块级，否则等于每次回调都同步下载一次公钥。
"""
import asyncio

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.service.storage.oss import oss_callback_verify as module


@pytest.fixture(autouse=True)
def _clean_public_key_cache():
    """每个用例前后都清空缓存，避免用例间互相污染。"""
    module.clear_public_key_cache()
    yield
    module.clear_public_key_cache()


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
