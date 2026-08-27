from typing import NoReturn
from collections.abc import Sequence
from datetime import datetime, timezone
from sqlmodel import Session, select, case, func
from sqlalchemy import Row

from app.entity.persistent.article import Article
from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.service.common_service import SoftDeleteService
from app.service.article_user_link_service import ArticleUserLinkService
from app.constant.value.article import TRANSFER_CONTENT_MAX_LENGTH, PRIVATE_ARTICLE_CONTENT_MAX_LENGTH
from app.db.decorators import transactional
from app.exception.errors import ArticleNotBelongsToUserException, ArticleDeleteFailedException
from app.utils.id import decode_id_or_raise


class ArticleService(SoftDeleteService[Article]):

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=Article)

    def get_visible(
            self,
            content_max_length: int,
            *,
            limit: int | None = None,
            offset: int = 0
    ) -> Sequence[Row]:
        """获取文章内容,保留内容的前content_max_length个字符"""
        statement: select[tuple[
            int,
            str,
            str | None,
            datetime | None,
            datetime | None
        ]] = select(  # type: ignore
            Article.id,
            Article.title,
            case(
                (func.length(Article.content) > content_max_length,
                 func.concat(func.substr(Article.content, 1, content_max_length), "")),
                value=None,
                else_=Article.content
            ).label("content"),
            Article.created_at,
            Article.updated_at
        ).where(
            (Article.is_visible == 1) & (Article.is_deleted == False)
        )
        if limit is not None:
            statement = statement.limit(limit).offset(offset)
        return self.session.exec(statement).all()

    def get_visible_count(self) -> int:
        statement = select(func.count()).select_from(Article).where(
            (Article.is_visible == 1) & (Article.is_deleted == False)
        )
        return self.session.exec(statement).one()

    def list_all_visible_articles(
            self,
            content_max_length: int,
            page: int = 1,
            page_size: int = 10
    ) -> tuple[Sequence[Row], int]:
        """不允许更长的内容长度，减少传输压力"""
        actual_length = (
            content_max_length
            if 0 <= content_max_length <= TRANSFER_CONTENT_MAX_LENGTH
            else TRANSFER_CONTENT_MAX_LENGTH
        )
        total = self.get_visible_count()
        offset = (page - 1) * page_size
        return self.get_visible(actual_length, limit=page_size, offset=offset), total

    def get_public_article_by_id(self, article_id: str) -> Article | None:
        decoded_article_id = decode_id_or_raise(article_id)
        statement = select(Article).where(
            (Article.id == decoded_article_id)
            & (Article.is_visible == 1)
            & (Article.is_deleted == False)
        )
        return self.session.exec(statement).first()

    @transactional()
    def create_article_by_user(self, *, user_id: int, article_create: ArticleCreate) -> Article:

        article_db = self.create(
            obj_in=Article.from_article_create(article_create=article_create, created_at=datetime.now(timezone.utc)))

        ArticleUserLinkService(self.session).create_article_user_connection_by_id(article_id=article_db.id,
                                                                                  user_id=user_id)
        article = Article.model_validate(article_db)
        return article

    @transactional()
    def delete_user_article(self, *, user_id: int, article_id: str) -> bool:
        decoded_article_id = decode_id_or_raise(article_id)
        self.validate_ownership(article_id=decoded_article_id, user_id=user_id)

        result = ArticleUserLinkService(session=self.session).delete_by_article_id(
            article_id=decoded_article_id) and self.delete_by_id(decoded_article_id)

        if not result:
            raise ArticleDeleteFailedException
        return True

    @transactional()
    def mark_user_article_as_deleted(self, user_id: int, article_id: str) -> bool:
        decoded_article_id = decode_id_or_raise(article_id)
        self.validate_ownership(article_id=decoded_article_id, user_id=user_id)
        return self.soft_delete(decoded_article_id)

    @transactional()
    def update_article_by_user(self, *, user_id: int, article_in: ArticleUpdate) -> Article:
        self.validate_ownership(article_id=article_in.id, user_id=user_id)
        return self.update_by_id(
            entity_id=article_in.id,
            entity_in=Article.from_article_update(
                article_update=article_in,
                updated_at=datetime.now(timezone.utc)
            )
        )

    def get_user_article_by_id(self, user_id: int, article_id: str) -> Article | None:
        decoded_article_id = decode_id_or_raise(article_id)
        self.validate_ownership(article_id=decoded_article_id, user_id=user_id)
        return self.get_by_id(entity_id=decoded_article_id)

    def validate_ownership(self, article_id: int, user_id: int) -> NoReturn | None:
        if not ArticleUserLinkService(self.session).is_article_belongs_to_user(user_id=user_id,
                                                                               article_id=article_id):
            raise ArticleNotBelongsToUserException(article_id=article_id, user_id=user_id)
        return

    def get_user_all_articles(
            self,
            user_id: int,
            content_max_length: int,
            *,
            limit: int | None = None,
            offset: int = 0
    ) -> Sequence[Row]:
        article_ids = [
            link.article_id
            for link in ArticleUserLinkService(self.session).get_user_all_article_id(user_id=user_id)
        ]
        if not article_ids:
            return []
        statement = select(  # type: ignore
            Article.id,
            Article.title,
            case(
                (func.length(Article.content) > content_max_length,
                 func.concat(func.substr(Article.content, 1, content_max_length), "")),
                value=None,
                else_=Article.content
            ).label("content"),
            Article.created_at,
            Article.updated_at
        ).where(
            Article.id.in_(article_ids),
            Article.is_deleted.is_(False)
        )

        if limit is not None:
            statement = statement.limit(limit).offset(offset)

        return self.session.exec(statement).all()

    def get_user_all_articles_count(self, user_id: int) -> int:
        article_ids = [
            link.article_id
            for link in ArticleUserLinkService(self.session).get_user_all_article_id(user_id=user_id)
        ]
        if not article_ids:
            return 0
        statement = select(func.count()).select_from(Article).where(
            Article.id.in_(article_ids),
            Article.is_deleted.is_(False)
        )
        return self.session.exec(statement).one()

    def get_user_all_truncate_articles(
            self,
            user_id: int,
            content_max_length: int,
            page: int = 1,
            page_size: int = 10
    ) -> tuple[Sequence[Row], int]:
        actual_length = (
            content_max_length
            if 0 <= content_max_length <= PRIVATE_ARTICLE_CONTENT_MAX_LENGTH
            else PRIVATE_ARTICLE_CONTENT_MAX_LENGTH
        )
        total = self.get_user_all_articles_count(user_id=user_id)
        offset = (page - 1) * page_size
        return self.get_user_all_articles(
            user_id=user_id,
            content_max_length=actual_length,
            limit=page_size,
            offset=offset
        ), total


if __name__ == "__main__":
    pass
