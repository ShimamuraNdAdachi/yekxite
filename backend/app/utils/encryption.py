import base64
import hashlib

from cryptography.fernet import Fernet
from sqlalchemy.types import TypeDecorator, Text

from app.core.config import Config

# 当前唯一的 DEK 包裹方案：服务端主密钥（Fernet）。未来升级为用户公钥时新增 scheme，
# 解包侧按 file_encryption.wrapping_scheme 判定；不在集合内的方案一律拒绝。
MASTER_KEY_WRAPPING_SCHEME = "server_master_v1"
SUPPORTED_WRAPPING_SCHEMES = frozenset({MASTER_KEY_WRAPPING_SCHEME})


class UnknownMasterKeyVersionError(ValueError):
    """keyring 中不存在请求的主密钥版本（配置缺失或版本已下线）。"""

    def __init__(self, version: int):
        super().__init__(f"no E2EE master key configured for version {version}")
        self.version = version


def _derive_key(secret: str) -> bytes:
    """由 .env 中的密钥派生 Fernet 密钥（32 字节 urlsafe base64）。"""
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _fernet_for(secret: str) -> Fernet:
    """为指定密钥构造 Fernet 实例。"""
    return Fernet(_derive_key(secret))


def build_master_fernets(secrets: dict[int, str]) -> dict[int, Fernet]:
    """把 ``{版本号: 原始密钥}`` 转换为 ``{版本号: Fernet}``。"""
    return {version: _fernet_for(secret) for version, secret in secrets.items()}


_fernet = _fernet_for(Config.ARTICLE_ENCRYPTION_KEY)
# 云盘文件加密主密钥 ring：key_version -> Fernet。读取历史文件时按记录中的版本分派，
# 因此轮换后旧文件仍可解包；新 DEK 始终用 current_master_key_version() 包裹。
_master_fernets = build_master_fernets(Config.master_keyring)


def current_master_key_version() -> int:
    """当前用于包裹新 DEK 的版本（新文件写入这个版本）。"""
    return Config.encryption.master_key_version


def master_key_versions() -> set[int]:
    """keyring 中可用的主密钥版本（仅用于运维/诊断输出）。"""
    return set(_master_fernets)


def get_master_fernet(version: int) -> Fernet:
    try:
        return _master_fernets[version]
    except KeyError as exc:
        raise UnknownMasterKeyVersionError(version) from exc


def encrypt_text(value: str) -> str:
    """加密为可存入 TEXT 列的 ASCII 字符串。"""
    return _fernet.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_text(token: str) -> str:
    """解密 ASCII 密文为原始字符串。"""
    return _fernet.decrypt(token.encode("ascii")).decode("utf-8")


class EncryptedText(TypeDecorator):
    """透明加解密文本列：写入时加密、读取时解密，Python 侧保持 str 类型。"""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return encrypt_text(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return decrypt_text(value)


def wrap_data_key(raw_key: bytes, version: int) -> str:
    """用指定版本的主密钥包裹文件数据密钥，产出可存 TEXT 列的 ASCII 字符串。

    版本必须显式传入：写入新 DEK 时传 ``current_master_key_version()``，
    重包裹历史 DEK 时传其原 ``key_version`` 解包、再传当前版本包裹。
    """
    return get_master_fernet(version).encrypt(raw_key).decode("ascii")


def unwrap_data_key(token: str, version: int) -> bytes:
    """用记录中的 ``key_version`` 对应的主密钥解包文件数据密钥。

    版本缺失抛 :class:`UnknownMasterKeyVersionError`；密钥不匹配或密文损坏
    由 Fernet 抛 ``InvalidToken``，由调用方映射为领域异常。
    """
    return get_master_fernet(version).decrypt(token.encode("ascii"))
