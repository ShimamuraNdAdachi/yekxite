from pydantic import RootModel
from collections.abc import Sequence
from sqlalchemy import Row

from app.schema.response.article_private import ArticlePrivate


class ArticlePrivateCollection(RootModel):
    root: list[ArticlePrivate]

    def __init__(self, root: list[ArticlePrivate] = None):
        super().__init__(root=root or [])

    @classmethod
    def convert_by_raw_article_rows(cls, articles_data: Sequence[Row]):
        if not articles_data:
            return cls([])
        public_list = []
        for row in articles_data:
            if not isinstance(row, Row):
                raise TypeError(f"list contains none Row type: {type(row)}")
            public_list.append(ArticlePrivate.from_tuple(tuple(row)))
        return cls(public_list)


ArticlePrivateCollection.model_rebuild()
