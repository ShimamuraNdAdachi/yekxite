from sqlalchemy import Column, DateTime, Text
from sqlmodel import SQLModel, Field
from datetime import datetime


class FileEncryption(SQLModel, table=True):
    """云盘文件加密元数据。

    存在的行即代表该 file 已加密（file 表本身不加密标记列）。
    DEK 由服务端生成并用主密钥包裹存储 —— 服务端托管密钥模型，
    见 docs 与 PR 说明：后端可解密，非零知识端到端加密。
    """

    __tablename__ = "file_encryption"
    id: int | None = Field(default=None, primary_key=True)
    # 逻辑外键指向 file.id（与项目其它表一致，不建真实外键）
    file_id: int = Field(index=True)
    owner_user_id: int
    algorithm: str
    # 密钥包裹方式：当前为服务端主密钥；预留 user_pubkey_v1 以便升级为真正的 E2EE
    wrapping_scheme: str
    key_version: int
    # Fernet(DEK)，可存 TEXT 列的 ASCII 字符串
    wrapped_key: str = Field(sa_column=Column(Text, nullable=False))
    chunk_size: int
    chunk_count: int
    # 每文件随机 8 字节，hex 编码
    content_nonce: str
    ciphertext_size: int
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
