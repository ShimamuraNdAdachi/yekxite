from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.entity.persistent.article import Article
from app.schema.encrypted_ID import SecretID
from app.utils.id import encode_id


class ArticlePublic(BaseModel):
    id: SecretID
    title: str
    content: str | None
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_tuple(cls, article_tuple: tuple[int, str, str | None, datetime, datetime | None]):
        """
        新增：通过 元组 tuple 初始化 ArticlePublic
        元组顺序：(id, title, content, created_at, updated_at)
        """
        return cls(
            id=encode_id(article_tuple[0]),
            title=article_tuple[1],
            content=article_tuple[2],
            created_at=article_tuple[3],
            updated_at=article_tuple[4],
        )

    @classmethod
    def from_article_entity(cls, article: Article):
        return cls(
            id=encode_id(article.id),
            title=article.title,
            content=article.content,
            created_at=article.created_at,
            updated_at=article.updated_at
        )
# def __init__(self, article_id, article_title, article_content, article_created_at, article_updated_at, /, **data: Any):
#     article_data = {
#         "id": article_id,
#         "title": article_title,
#         "content": article_content,
#         "created_at": article_created_at,
#         "updated_at": article_updated_at
#     }
#     article_data.update(data)
#     super().__init__(**article_data)
