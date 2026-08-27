from pydantic import BaseModel, Field, ConfigDict

from app.constant.value.article import TITLE_MAX_LENGTH, CONTENT_MAX_LENGTH
from app.schema.encrypted_ID import SecretID


class ArticleUpdate(BaseModel):
    id: SecretID
    title: str = Field(min_length=1, max_length=TITLE_MAX_LENGTH)
    content: str | None = Field(max_length=CONTENT_MAX_LENGTH)
    is_visible: bool

    model_config = ConfigDict(from_attributes=True)
