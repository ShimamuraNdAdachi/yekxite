"""OSS V4 PostObject 直传签名的单元测试。

`OssService._sdk_generate_signature` 手写了 policy、scope 串与 4 级 HMAC 派生密钥，
原先被所有上传测试整体 mock 掉 —— 一旦写错只会在生产环境以 OSS 403 的形式暴露。
这里桩掉 STS（唯一的外部依赖），独立重算签名密钥并交叉验证。
"""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

import pytest

from app.constant.url import OSS_REQUEST_VERSION
from app.service.storage.oss.oss_service import OssService

FAKE_STS = {
    "AccessKeyId": "STS.test-key-id",
    "AccessKeySecret": "test-access-key-secret",
    "SecurityToken": "test-security-token",
}
OBJECT_KEY = "user/1/drive_file/abcdef"


@pytest.fixture
def signature(monkeypatch):
    """生成一次签名，并把时间点一起返回便于独立重算。"""
    monkeypatch.setattr(OssService, "_sdk_get_sts_credentials", staticmethod(lambda: FAKE_STS))
    fixed_now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)

    class _FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr("app.service.storage.oss.oss_service.datetime", _FixedDatetime)
    data, expire_at = OssService._sdk_generate_signature(OBJECT_KEY)
    return data, expire_at, fixed_now


def _expected_signing_key(secret: str, date_stamp: str, region: str) -> bytes:
    """独立实现阿里云 V4 派生：kDate -> kRegion -> kService -> kSigning。"""
    date_key = hmac.new(("aliyun_v4" + secret).encode(), date_stamp.encode(), hashlib.sha256).digest()
    region_key = hmac.new(date_key, region.encode(), hashlib.sha256).digest()
    service_key = hmac.new(region_key, b"oss", hashlib.sha256).digest()
    return hmac.new(service_key, OSS_REQUEST_VERSION.encode(), hashlib.sha256).digest()


class TestPolicyContent:
    def test_policy_is_base64_json(self, signature):
        data, _, _ = signature
        policy = json.loads(base64.b64decode(data["policy"]).decode())
        assert isinstance(policy["conditions"], list)
        assert policy["expiration"].endswith("Z")

    def test_policy_pins_the_object_key(self, signature):
        """必须用 eq 条件把 key 钉死，否则签名可用于写任意对象。"""
        data, _, _ = signature
        policy = json.loads(base64.b64decode(data["policy"]).decode())
        assert ["eq", "$key", OBJECT_KEY] in policy["conditions"]

    def test_policy_carries_sts_token_and_date(self, signature):
        data, _, now = signature
        policy = json.loads(base64.b64decode(data["policy"]).decode())
        date_stamp = now.strftime("%Y%m%d")
        flattened = [json.dumps(condition, sort_keys=True) for condition in policy["conditions"]]

        assert any(FAKE_STS["SecurityToken"] in item for item in flattened)
        assert any(date_stamp in item for item in flattened)

    def test_callback_condition_is_base64_json(self, signature):
        data, _, _ = signature
        policy = json.loads(base64.b64decode(data["policy"]).decode())
        callback_conditions = [
            condition["callback"] for condition in policy["conditions"] if "callback" in condition
        ]
        assert callback_conditions, "policy is missing the callback condition"

        # encode_oss_callback 产出 base64(JSON)，OSS 会解出回调地址与回调 body
        decoded = json.loads(base64.b64decode(callback_conditions[0]).decode())
        assert decoded["callbackUrl"].endswith("/callback")
        assert "bucket=${bucket}" in decoded["callbackBody"]
        assert decoded["callbackBodyType"] == "application/x-www-form-urlencoded"


class TestCredentialScope:
    def test_form_credential_matches_the_signed_policy(self, signature):
        """表单里的 x-oss-credential 必须与 policy 中签名的那个完全一致。

        二者不一致时 OSS 会以签名不匹配拒绝（且只在生产暴露）。
        """
        data, _, _ = signature
        policy = json.loads(base64.b64decode(data["policy"]).decode())
        policy_credential = next(
            condition["x-oss-credential"]
            for condition in policy["conditions"]
            if isinstance(condition, dict) and "x-oss-credential" in condition
        )
        assert data["x_oss_credential"] == policy_credential

    def test_credential_scope_has_four_parts(self, signature):
        data, _, now = signature
        cred = data["x_oss_credential"]
        parts = cred.split("/")
        assert len(parts) == 5, f"credential should be structured as akid/date/region/service/version, got {cred}"
        assert parts[0] == FAKE_STS["AccessKeyId"]
        assert parts[1] == now.strftime("%Y%m%d")
        assert parts[3] == "oss"
        assert parts[4] == OSS_REQUEST_VERSION

    def test_security_token_included(self, signature):
        data, _, _ = signature
        assert data["x-oss-security-token"] == FAKE_STS["SecurityToken"]


class TestSignatureComputation:
    def test_signature_matches_independently_derived_key(self, signature):
        """交叉验证：用真实 HMAC 链独立重算，签名必须一致。

        如果实现里把派生顺序写错（date/region/service 颠倒），这里会失败。
        """
        data, _, now = signature
        region = data["x_oss_credential"].split("/")[2]
        date_stamp = now.strftime("%Y%m%d")

        signing_key = _expected_signing_key(FAKE_STS["AccessKeySecret"], date_stamp, region)
        expected = hmac.new(
            signing_key, data["policy"].encode("ascii"), hashlib.sha256
        ).hexdigest()

        assert data["x-oss-signature"] == expected

    def test_signature_is_lowercase_hex(self, signature):
        data, _, _ = signature
        assert len(data["x-oss-signature"]) == 64
        assert data["x-oss-signature"] == data["x-oss-signature"].lower()

    def test_signature_version_and_date_format(self, signature):
        data, _, _ = signature
        from app.constant.value.oss import X_OSS_SIGNATURE_VERSION

        assert data["x_oss_signature_version"] == X_OSS_SIGNATURE_VERSION
        assert data["x_oss_date"].endswith("Z")


class TestUploadSignatureShape:
    def test_create_upload_signature_exposes_form_data(self, monkeypatch):
        monkeypatch.setattr(OssService, "_sdk_get_sts_credentials", staticmethod(lambda: FAKE_STS))
        sig = OssService().create_upload_signature(OBJECT_KEY)

        assert sig.method == "POST"
        assert sig.strategy == "form"
        assert sig.object_key == OBJECT_KEY
        assert sig.upload_url.startswith("https://")

        # OSS PostObject 表单必须包含以下字段，缺一不可
        for field in (
            "policy",
            "x-oss-signature-version",
            "x-oss-credential",
            "x-oss-date",
            "x-oss-signature",
            "x-oss-security-token",
            "callback",
        ):
            assert field in sig.form_data, f"form data is missing field {field}"
