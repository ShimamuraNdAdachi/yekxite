import base64
import hashlib

from cryptography.fernet import Fernet
from sqlalchemy.types import TypeDecorator, Text

from app.core.config import Config


def _derive_key(secret: str) -> bytes:
    """由 .env 中的密钥派生 Fernet 密钥（32 字节 urlsafe base64）。"""
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _fernet_for(secret: str) -> Fernet:
    """为指定密钥构造 Fernet 实例。"""
    return Fernet(_derive_key(secret))


_fernet = _fernet_for(Config.ARTICLE_ENCRYPTION_KEY)
# 云盘文件加密主密钥：用于包裹每个文件的数据密钥（DEK）
_master_fernet = _fernet_for(Config.E2EE_MASTER_KEY)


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


def wrap_data_key(raw_key: bytes) -> str:
    """用主密钥包裹文件数据密钥，产出可存 TEXT 列的 ASCII 字符串。"""
    return _master_fernet.encrypt(raw_key).decode("ascii")


def unwrap_data_key(token: str) -> bytes:
    """用主密钥解包文件数据密钥。"""
    return _master_fernet.decrypt(token.encode("ascii"))
