from sqlmodel import SQLModel, Field, UniqueConstraint


class ArticleUserLink(SQLModel, table=True):
    __tablename__ = "article_user_link"
    __table_args__ = (UniqueConstraint("article_id", "user_id"),)
    id: int | None = Field(default=None, primary_key=True)
    article_id: int
    user_id: int
