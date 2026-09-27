from pydantic import BaseModel


class EncryptionMetadata(BaseModel):
    """下载解密所需的分块加密参数。

    key 为明文 DEK（base64）—— 授权用户（owner/editor/viewer）即可取得，
    这是服务端托管密钥模型的固有性质，等价于「有读权限即有解密能力」。
    """

    algorithm: str
    key: str  # base64 编码的 DEK
    content_nonce: str  # hex，16 字符
    chunk_size: int
    chunk_count: int
    plaintext_size: int
    ciphertext_size: int
