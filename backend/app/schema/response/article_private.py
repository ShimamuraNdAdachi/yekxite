from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.entity.persistent.article import Article
from app.schema.article_row import ArticleRow
from app.schema.encrypted_ID import SecretIDOut
from app.constant.value.article import PRIVATE_ARTICLE_CONTENT_MAX_LENGTH


class ArticlePrivate(BaseModel):
    id: SecretIDOut
    title: str
    content: str | None
    is_visible: bool
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_article_entity(cls, article: Article):
        return cls(
            id=article.id,
            title=article.title,
            content=article.content,
            is_visible=article.is_visible,
            created_at=article.created_at,
            updated_at=article.updated_at
        )

    @classmethod
    def from_row(
            cls,
            row: ArticleRow
    ):
        return cls(
            id=row.id,
            title=row.title,
            content=row.content,
            is_visible=row.is_visible,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
