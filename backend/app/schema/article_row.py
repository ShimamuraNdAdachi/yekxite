from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple


class ArticleRow(NamedTuple):
    """select() 多列投影出的文章行。

    列顺序必须与 ArticleService 的投影保持一致：
        (id, title, content_preview AS content, is_visible, created_at, updated_at)
    用 NamedTuple 而非裸 tuple：调用方可以按名字取字段（row.is_visible），
    不必回查 select 语句，也不受列顺序调整影响。
    """

    id: int
    title: str
    content: str | None
    is_visible: bool
    created_at: datetime
    updated_at: datetime | None
    
    @classmethod
    def from_projection(cls, row: Sequence) -> "ArticleRow":
        """把 SQLAlchemy Row（或等价的位置序列）转成命名行。"""
        return cls(*row)
    