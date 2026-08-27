from pydantic import BaseModel, Field

from app.constant.value.article import TITLE_MAX_LENGTH, CONTENT_MAX_LENGTH


class ArticleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=TITLE_MAX_LENGTH)
    content: str | None = Field(max_length=CONTENT_MAX_LENGTH)
    is_visible: bool
