from sqlalchemy import Column, DateTime
from sqlmodel import SQLModel, Field
from datetime import datetime, timezone

from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.utils.encryption import EncryptedText
from app.constant.value.article import CONTENT_PREVIEW_LENGTH


def make_content_preview(content: str | None) -> str | None:
    """生成列表用摘要：取内容前 CONTENT_PREVIEW_LENGTH 个字符。"""
    if content is None:
        return None
    return content[:CONTENT_PREVIEW_LENGTH]


class Article(SQLModel, table=True):
    __tablename__ = "article"
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(sa_column=Column(EncryptedText, nullable=False))
    content: str | None = Field(default=None, sa_column=Column(EncryptedText))
    content_preview: str | None = Field(default=None, sa_column=Column(EncryptedText))
    is_visible: bool
    created_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True)))
    is_deleted: bool = Field(default=False)

    @classmethod
    def from_article_create(cls, article_create: ArticleCreate, created_at: datetime):
        return cls(
            **article_create.model_dump(),
            content_preview=make_content_preview(article_create.content),
            created_at=created_at
        )

    @classmethod
    def from_article_update(cls, article_update: ArticleUpdate, updated_at: datetime):
        return cls(
            id=article_update.id,
            **article_update.model_dump(exclude={"id"}),
            content_preview=make_content_preview(article_update.content),
            updated_at=updated_at
        )
