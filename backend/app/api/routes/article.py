from fastapi import APIRouter, status

from app.service.article_service import ArticleService
from app.service.article_user_link_service import ArticleUserLinkService
from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.schema.response.result_response import ResultResponse
from app.schema.response.article_private import ArticlePrivate
from app.schema.response.article_public import ArticlePublic
from app.schema.response.article_id_list import ArticleIDList
from app.schema.page import Page
from app.schema.encrypted_ID import SecretID
from app.utils.length_limit import ensure_valid_length
from app.api.deps import CurrentUser, SessionDep
from app.constant.value.article import PUBLIC_ARTICLE_CONTENT_MAX_LENGTH, PRIVATE_ARTICLE_CONTENT_MAX_LENGTH
from app.constant.message.utils import DELETE_SUCCESS_MESSAGE
from app.constant.url import (
    ARTICLE_URL,
    ARTICLE_LIST_URL,
    ARTICLE_CREATE_URL,
    ARTICLE_DELETE_URL,
    ARTICLE_MODIFY_URL,
    ARTICLE_GET_URL,
    GET_ALL_ARTICLE_ID_URL,
    ARTICLE_MY_LIST_URL,
    ARTICLE_PUBLIC_SHOW_URL
)

router = APIRouter(prefix=f"/{ARTICLE_URL}", tags=["article"])


@router.post(f"/{ARTICLE_CREATE_URL}")
def create_article(
        *,
        session: SessionDep,
        article_in: ArticleCreate,
        current_user: CurrentUser
):
    article = ArticleService(session).create_article_by_user(
        user_id=current_user.id,
        article_create=article_in)
    return ResultResponse.from_pydantic_object(status_code=status.HTTP_201_CREATED,
                                               data=ArticlePrivate.from_article_entity(article))


@router.post(f"/{ARTICLE_DELETE_URL}")
def delete_article(*, session: SessionDep, current_user: CurrentUser, article_id: SecretID):
    return ResultResponse.result(
        message=DELETE_SUCCESS_MESSAGE,
        success=ArticleService(session=session).mark_user_article_as_deleted(
            user_id=current_user.id,
            article_id=article_id
        )
    )


@router.post(f"/{ARTICLE_MODIFY_URL}")
def modify_article(*, session: SessionDep, current_user: CurrentUser, article_in: ArticleUpdate):
    return ResultResponse.from_pydantic_object(
        status_code=status.HTTP_200_OK,
        data=ArticleService(session).update_article_by_user(
            user_id=current_user.id,
            article_in=article_in
        )
    )


@router.get(f"/{ARTICLE_GET_URL}")
def get_article(*, session: SessionDep, current_user: CurrentUser, article_id: SecretID):
    article = ArticleService(session).get_user_article_by_id(article_id=article_id, user_id=current_user.id)
    return ResultResponse.from_pydantic_object(
        status_code=status.HTTP_200_OK,
        data=ArticlePrivate.from_article_entity(article) if article else None
    )


@router.get(f"/{ARTICLE_PUBLIC_SHOW_URL}")
def get_public_article(*, session: SessionDep, article_id: SecretID):
    article = ArticleService(session).get_public_article_by_id(article_id)
    return ResultResponse.ok(
        data=ArticlePublic.from_article_entity(article) if article else None
    )


@router.get(f"/{GET_ALL_ARTICLE_ID_URL}")
def get_user_all_article_id(*, session: SessionDep, current_user: CurrentUser):
    return ResultResponse.ok(
        data=ArticleIDList.from_link_orm_list(ArticleUserLinkService(session).get_user_all_article_id(current_user.id))
    )


@router.get(f"/{ARTICLE_MY_LIST_URL}")
def get_user_all_articles(
        *,
        session: SessionDep,
        current_user: CurrentUser,
        content_max_length: int = PRIVATE_ARTICLE_CONTENT_MAX_LENGTH,
        page: int = 1,
        page_size: int = 10
):
    article_rows, total = ArticleService(session).get_user_all_truncate_articles(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        content_max_length=content_max_length
    )
    items = [ArticlePrivate.from_row(article_row) for article_row in article_rows]
    return ResultResponse.ok(
        data=Page[ArticlePrivate](items=items, total=total, page=page, page_size=page_size)
    )


@router.post(f"/{ARTICLE_LIST_URL}")
def list_all_articles(
        *,
        session: SessionDep,
        content_max_length: int = PUBLIC_ARTICLE_CONTENT_MAX_LENGTH,
        page: int = 1,
        page_size: int = 10
):
    rows, total = ArticleService(session).list_all_visible_articles_with_truncated_content(
        page=page,
        page_size=page_size,
        content_max_length=content_max_length
    )
    items = [ArticlePublic.from_row(row) for row in rows]
    return ResultResponse.ok(
        data=Page[ArticlePublic](items=items, total=total, page=page, page_size=page_size)
    )