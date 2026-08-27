from fastapi import APIRouter, status

from app.service.article_service import ArticleService
from app.service.article_user_link_service import ArticleUserLinkService
from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.schema.response.result_response import ResultResponse
from app.schema.response.article_private import ArticlePrivate
from app.schema.response.article_public import ArticlePublic
from app.schema.response.article_id_list import ArticleIDList
from app.schema.response.article_private_collection import ArticlePrivateCollection
from app.schema.response.article_public_collection import ArticlePublicCollection
from app.schema.page import Page
from app.api.deps import CurrentUser, SessionDep
from app.constant.value.article import TRANSFER_CONTENT_MAX_LENGTH, PRIVATE_ARTICLE_CONTENT_MAX_LENGTH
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


@router.post(f"/{ARTICLE_LIST_URL}")
def list_all_articles(
        *,
        session: SessionDep,
        content_max_length: int = TRANSFER_CONTENT_MAX_LENGTH,
        page: int = 1,
        page_size: int = 10
):
    rows, total = ArticleService(session).list_all_visible_articles(content_max_length, page, page_size)
    items = ArticlePublicCollection.convert_by_raw_article_rows(rows).root
    return ResultResponse(
        status_code=status.HTTP_200_OK,
        data=Page[ArticlePublic](items=items, total=total, page=page, page_size=page_size)
    )


@router.post(f"/{ARTICLE_CREATE_URL}")
def create_article(
        *,
        session: SessionDep,
        article_in: ArticleCreate,
        current_user: CurrentUser
):
    return ResultResponse.from_pydantic_object(status_code=status.HTTP_201_CREATED,
                                               data=ArticleService(session).create_article_by_user(
                                                   user_id=current_user.id,
                                                   article_create=article_in))


@router.post(f"/{ARTICLE_DELETE_URL}")
def delete_article(*, session: SessionDep, current_user: CurrentUser, article_id: str):
    return ResultResponse(
        status_code=status.HTTP_200_OK,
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
def get_article(*, session: SessionDep, current_user: CurrentUser, article_id: str):
    return ResultResponse.from_pydantic_object(
        status_code=status.HTTP_200_OK,
        data=ArticlePrivate.from_article_entity(
            ArticleService(session).get_user_article_by_id(article_id=article_id, user_id=current_user.id))
    )


@router.get(f"/{ARTICLE_PUBLIC_SHOW_URL}")
def get_public_article(*, session: SessionDep, article_id: str):
    article = ArticleService(session).get_public_article_by_id(article_id)
    return ResultResponse(
        status_code=status.HTTP_200_OK,
        data=ArticlePublic.from_article_entity(article) if article else None
    )


@router.get(f"/{GET_ALL_ARTICLE_ID_URL}")
def get_user_all_article_id(*, session: SessionDep, current_user: CurrentUser):
    return ResultResponse(
        status_code=status.HTTP_200_OK,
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
    rows, total = ArticleService(session).get_user_all_truncate_articles(
        user_id=current_user.id,
        content_max_length=content_max_length,
        page=page,
        page_size=page_size
    )
    items = ArticlePrivateCollection.convert_by_raw_article_rows(rows).root
    return ResultResponse(
        status_code=status.HTTP_200_OK,
        data=Page[ArticlePrivate](items=items, total=total, page=page, page_size=page_size)
    )
