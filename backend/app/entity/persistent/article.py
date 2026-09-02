from sqlmodel import SQLModel, Field
from datetime import datetime, timezone

from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate


# from sqlmodel import SQLModel
# from app.core.db import engine
# SQLModel.metadata.create_all(engine)

class Article(SQLModel, table=True):
    __tablename__ = "article"
    id: int | None = Field(default=None, primary_key=True)
    title: str
    content: str | None = Field(default=None)
    is_visible: bool
    created_at: datetime
    updated_at: datetime | None = Field(default=None)
    is_deleted: bool = Field(default=False)

    @classmethod
    def from_article_create(cls, article_create: ArticleCreate, created_at: datetime):
        return cls(
            **article_create.model_dump(),
            created_at=created_at
        )

    @classmethod
    def from_article_update(cls, article_update: ArticleUpdate, updated_at: datetime):
        return cls(
            id=article_update.id,
            **article_update.model_dump(exclude={"id"}),
            updated_at=updated_at
        )
