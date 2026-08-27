from pydantic import RootModel
from collections.abc import Sequence
from sqlalchemy import Row

from app.schema.response.article_public import ArticlePublic
from app.entity.persistent.article import Article


class ArticlePublicCollection(RootModel):
    root: list[ArticlePublic]

    def __init__(self, root: list[ArticlePublic] = None):
        super().__init__(root=root or [])

    @classmethod
    def convert_by_raw_article_data(cls, article_data: Article | Sequence[Article] | None):
        if article_data is None:
            return cls([])
        # 处理单个Article实例的情况
        if isinstance(article_data, Article):
            single_list = [ArticlePublic.from_article_entity(article_data)]
            return cls(single_list)
        # 处理Article列表的情况
        elif isinstance(article_data, list):
            public_list = []
            for article in article_data:
                # 增加类型校验，避免列表中混入非Article对象
                if not isinstance(article, Article):
                    raise TypeError(f"list contains none Article type: {type(article)}")
                public_list.append(ArticlePublic.from_article_entity(article))
            return cls(public_list)
        # 处理非法输入类型
        else:
            raise TypeError(
                f"input type must be Article instance or Article List,current type: {type(article_data)}"
            )

    @classmethod
    def convert_by_raw_article_rows(cls, article_data: Row | Sequence[Row] | None):
        if article_data is None:
            return cls([])
        if isinstance(article_data, Row):
            single_list = [ArticlePublic.from_tuple(tuple(article_data))]
            return cls(single_list)
        elif isinstance(article_data, list):
            public_list = []
            for article in article_data:
                if not isinstance(article, Row):
                    raise TypeError(f"list contains none Article type: {type(article)}")
                public_list.append(ArticlePublic.from_tuple(tuple(article)))
            return cls(public_list)
        else:
            raise TypeError(
                f"input type must be Article instance or Article List,current type: {type(article_data)}"
            )


ArticlePublicCollection.model_rebuild()
