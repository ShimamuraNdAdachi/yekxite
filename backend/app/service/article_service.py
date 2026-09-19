from typing import NoReturn
from datetime import datetime, timezone
from sqlmodel import Session, select, func

from app.entity.persistent.article import Article
from app.schema.article_row import ArticleRow
from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.service.common_service import SoftDeleteService
from app.service.article_user_link_service import ArticleUserLinkService
from app.service.pagination import normalize_pagination
from app.db.decorators import transactional
from app.exception.errors import ArticleNotBelongsToUserException, ArticleDeleteFailedException
from app.utils.length_limit import ensure_valid_length
from app.constant.value.article import PUBLIC_ARTICLE_CONTENT_MAX_LENGTH, PRIVATE_ARTICLE_CONTENT_MAX_LENGTH

def _truncate_article_content(article_rows: list[ArticleRow], content_max_length: int) -> list[ArticleRow]:
    """把已解密的摘要列按 content_max_length 截断，转为 (id, title, content, created_at, updated_at) 元组。"""
    result = []
    for article_row in article_rows:
        content = article_row.content
        result.append(ArticleRow(
            id=article_row.id,
            title=article_row.title,
            content=content[:content_max_length],
            is_visible=article_row.is_visible,
            created_at=article_row.created_at,
            updated_at=article_row.updated_at
        ))
    return result

def _to_article_rows(rows) -> list[ArticleRow]:
    """把 select 投影结果转成命名行；截断由 DTO 层按需调用 ArticleRow.truncate 完成。"""
    return [ArticleRow.from_projection(row) for row in rows]


class ArticleService(SoftDeleteService[Article]):

    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=Article)

    def get_visible(
            self,
            *,
            limit: int | None = None,
            offset: int = 0
    ) -> list[ArticleRow]:
        """获取全部可见文章行（不截断正文，截断属于 DTO 层的传输策略）"""
        statement = select(
            Article.id,
            Article.title,
            Article.content_preview.label("content"),
            Article.is_visible,
            Article.created_at,
            Article.updated_at
        ).where(
            (Article.is_visible.is_(True)) & (Article.is_deleted == False)
        )
        if limit is not None:
            statement = statement.limit(limit).offset(offset)
        return _to_article_rows(self.session.exec(statement).all())

    def get_visible_count(self) -> int:
        statement = select(func.count()).select_from(Article).where(
            (Article.is_visible.is_(True)) & (Article.is_deleted == False)
        )
        return self.session.exec(statement).one()

    def list_all_visible_articles(
            self,
            page: int = 1,
            page_size: int = 10
    ) -> tuple[list[ArticleRow], int]:
        offset, limit = normalize_pagination(page, page_size)
        total = self.get_visible_count()
        return self.get_visible(limit=limit, offset=offset), total

    def list_all_visible_articles_with_truncated_content(
            self,
            page: int = 1,
            page_size: int = 10,
            content_max_length: int = PUBLIC_ARTICLE_CONTENT_MAX_LENGTH
    ) -> tuple[list[ArticleRow], int]:
        offset, limit = normalize_pagination(page, page_size)
        total = self.get_visible_count()
        article_rows = self.get_visible(limit=limit, offset=offset)
        return _truncate_article_content(article_rows, ensure_valid_length(content_max_length, upper_bound=PUBLIC_ARTICLE_CONTENT_MAX_LENGTH)), total

    def get_public_article_by_id(self, article_id: int) -> Article | None:
        statement = select(Article).where(
            (Article.id == article_id)
            & (Article.is_visible.is_(True))
            & (Article.is_deleted == False)
        )
        return self.session.exec(statement).first()

    @transactional()
    def create_article_by_user(self, *, user_id: int, article_create: ArticleCreate) -> Article:
        article_db = self.create(
            obj_in=Article.from_article_create(article_create=article_create, created_at=datetime.now(timezone.utc)))

        ArticleUserLinkService(self.session).create_article_user_connection_by_id(article_id=article_db.id,
                                                                                  user_id=user_id)
        return article_db

    @transactional()
    def delete_user_article(self, *, user_id: int, article_id: int) -> bool:
        self.validate_ownership(article_id=article_id, user_id=user_id)

        result = ArticleUserLinkService(session=self.session).delete_by_article_id(
            article_id=article_id) and self.delete_by_id(article_id)

        if not result:
            raise ArticleDeleteFailedException
        return True

    @transactional()
    def mark_user_article_as_deleted(self, user_id: int, article_id: int) -> bool:
        self.validate_ownership(article_id=article_id, user_id=user_id)
        return self.soft_delete(article_id)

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

    def get_user_article_by_id(self, user_id: int, article_id: int) -> Article | None:
        self.validate_ownership(article_id=article_id, user_id=user_id)
        return self.get_by_id(entity_id=article_id)

    def validate_ownership(self, article_id: int, user_id: int) -> NoReturn | None:
        if not ArticleUserLinkService(self.session).is_article_belongs_to_user(user_id=user_id,
                                                                               article_id=article_id):
            raise ArticleNotBelongsToUserException(article_id=article_id, user_id=user_id)
        return

    def get_user_all_articles(
            self,
            user_id: int,
            *,
            limit: int | None = None,
            offset: int = 0
    ) -> list[ArticleRow]:
        article_ids = [
            link.article_id
            for link in ArticleUserLinkService(self.session).get_user_all_article_id(user_id=user_id)
        ]
        if not article_ids:
            return []
        statement = select(
            Article.id,
            Article.title,
            Article.content_preview.label("content"),
            Article.is_visible,
            Article.created_at,
            Article.updated_at
        ).where(
            Article.id.in_(article_ids),
            Article.is_deleted.is_(False)
        )

        if limit is not None:
            statement = statement.limit(limit).offset(offset)

        return _to_article_rows(self.session.exec(statement).all())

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

    def list_user_articles(
            self,
            user_id: int,
            page: int = 1,
            page_size: int = 10
    ) -> tuple[list[ArticleRow], int]:
        """分页返回用户名下的文章行"""
        offset, limit = normalize_pagination(page, page_size)
        total = self.get_user_all_articles_count(user_id=user_id)
        return self.get_user_all_articles(
            user_id=user_id,
            limit=limit,
            offset=offset
        ), total
    
    def get_user_all_truncate_articles(
            self,
            user_id: int,
            content_max_length: int = PRIVATE_ARTICLE_CONTENT_MAX_LENGTH,
            page: int = 1,
            page_size: int = 10
    ) -> tuple[list[ArticleRow], int]:
        offset, limit = normalize_pagination(page, page_size)
        total = self.get_user_all_articles_count(user_id=user_id)
        article_rows = self.get_user_all_articles(
            user_id=user_id,
            limit=limit,
            offset=offset
        )
        return _truncate_article_content(article_rows, ensure_valid_length(content_max_length, upper_bound=PRIVATE_ARTICLE_CONTENT_MAX_LENGTH)), total