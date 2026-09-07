import base64
import hashlib

from cryptography.fernet import Fernet
from sqlalchemy.types import TypeDecorator, Text

from app.core.config import Config


def _derive_key(secret: str) -> bytes:
    """由 .env 中的 ARTICLE_ENCRYPTION_KEY 派生 Fernet 密钥（32 字节 urlsafe base64）。"""
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


_fernet = Fernet(_derive_key(Config.ARTICLE_ENCRYPTION_KEY))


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
