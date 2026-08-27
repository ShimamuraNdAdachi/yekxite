from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.entity.persistent.article import Article
from app.schema.encrypted_ID import SecretID
from app.utils.id import encode_id


class ArticlePrivate(BaseModel):
    id: SecretID
    title: str
    content: str | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_article_entity(cls, article: Article):
        return cls(
            id=encode_id(article.id),
            title=article.title,
            content=article.content,
            created_at=article.created_at,
            updated_at=article.updated_at
        )

    @classmethod
    def from_tuple(cls, article_tuple: tuple[int, str, str | None, datetime, datetime | None]):
        return cls(
            id=encode_id(article_tuple[0]),
            title=article_tuple[1],
            content=article_tuple[2],
            created_at=article_tuple[3],
            updated_at=article_tuple[4],
        )
