from collections.abc import Sequence
from pydantic import RootModel

from app.entity.persistent.article_user_link import ArticleUserLink
from app.utils.id import encode_id


class ArticleIDList(RootModel):
    root: list[str]

    def __init__(self, root: list[str] = None):
        super().__init__(root=root or [])

    @classmethod
    def from_link_orm_list(cls, article_user_list: Sequence[ArticleUserLink]):
        if not article_user_list:
            return cls([])
        return cls([encode_id(article_user.article_id) for article_user in article_user_list])
