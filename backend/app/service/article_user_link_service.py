from sqlmodel import Session, select

from app.service.common_service import GenericService
from app.entity.persistent.article_user_link import ArticleUserLink
from app.db.decorators import handle_db_error


class ArticleUserLinkService(GenericService[ArticleUserLink]):
    def __init__(self, session: Session):
        super().__init__(session=session, entity_class=ArticleUserLink)

    def is_article_belongs_to_user(self, user_id: int, article_id: int) -> bool:
        statement = select(ArticleUserLink).where(
            (ArticleUserLink.article_id == article_id) & (ArticleUserLink.user_id == user_id)
        )

        valid = self.session.exec(statement).first()

        if valid is None:
            return False
        return True

    @handle_db_error()
    def create_article_user_connection_by_id(self, article_id: int, user_id: int):
        connection = ArticleUserLink(article_id=article_id, user_id=user_id)
        article_user_connection = self.create(obj_in=connection)
        return article_user_connection

    @handle_db_error()
    def delete_by_article_id(self, article_id: int):
        statement = select(ArticleUserLink).where(
            ArticleUserLink.article_id == article_id
        )
        connection = self.session.exec(statement).first()
        if connection is None:
            # 没有归属关系时不是错误，交给调用方按"删除失败"处理，避免 None.id 抛 AttributeError
            return False
        return self.delete_by_id(connection.id)

    def get_user_all_article_id(self, user_id: int):
        statement = select(ArticleUserLink).where(
            ArticleUserLink.user_id == user_id
        )
        return self.session.exec(statement).all()
