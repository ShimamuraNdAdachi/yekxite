"""分页参数边界：非法 page / page_size 必须返回 400，而不是把负 OFFSET 交给数据库。"""
import pytest
from fastapi import status

from app.constant.url import (
    API_URL,
    V1_URL,
    ARTICLE_URL,
    ARTICLE_LIST_URL,
    ARTICLE_MY_LIST_URL,
)
from app.constant.value.page import MAX_PAGE_SIZE
from app.exception.errors import InvalidPaginationParamsException
from app.service.pagination import normalize_pagination
from test.utils import register_and_login

TEST_URL = f"/{API_URL}/{V1_URL}/{ARTICLE_URL}"


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


BAD_CASES = [
    {"page": 0},
    {"page": -1},
    {"page_size": 0},
    {"page_size": -5},
    {"page_size": MAX_PAGE_SIZE + 1},
]


class TestNormalizePagination:
    """共享归一化函数的单元测试（文章列表与 admin 用户列表共用）。"""

    def test_offset_and_limit_derived(self):
        assert normalize_pagination(1, 10) == (0, 10)
        assert normalize_pagination(3, 20) == (40, 20)

    def test_boundary_values_allowed(self):
        assert normalize_pagination(1, 1) == (0, 1)
        assert normalize_pagination(1, MAX_PAGE_SIZE) == (0, MAX_PAGE_SIZE)

    @pytest.mark.parametrize("page,page_size", [
        (0, 10), (-1, 10), (1, 0), (1, -5), (1, MAX_PAGE_SIZE + 1),
    ])
    def test_invalid_params_raise(self, page, page_size):
        with pytest.raises(InvalidPaginationParamsException):
            normalize_pagination(page, page_size)


class TestPublicListPaginationBounds:
    """公开列表：page=0 会生成 OFFSET -page_size，SQLite 容忍但 PostgreSQL 报错。"""

    def test_all_invalid_combinations_rejected(self, test_client):
        for params in BAD_CASES:
            res = test_client.post(f"{TEST_URL}/{ARTICLE_LIST_URL}", params=params)
            assert res.status_code == status.HTTP_400_BAD_REQUEST, f"{params} -> {res.status_code}"
            assert res.json()["success"] is False

    def test_boundary_values_accepted(self, test_client):
        for params in ({"page": 1, "page_size": 1}, {"page": 1, "page_size": MAX_PAGE_SIZE}):
            res = test_client.post(f"{TEST_URL}/{ARTICLE_LIST_URL}", params=params)
            assert res.status_code == status.HTTP_200_OK, f"{params} -> {res.json()}"


class TestMyArticlesPaginationBounds:
    def test_invalid_params_rejected(self, test_client):
        _, token = register_and_login(test_client)
        for params in BAD_CASES:
            res = test_client.get(
                f"{TEST_URL}/{ARTICLE_MY_LIST_URL}", headers=_auth(token), params=params
            )
            assert res.status_code == status.HTTP_400_BAD_REQUEST, f"{params} -> {res.status_code}"

    def test_boundary_values_accepted(self, test_client):
        _, token = register_and_login(test_client)
        res = test_client.get(
            f"{TEST_URL}/{ARTICLE_MY_LIST_URL}",
            headers=_auth(token),
            params={"page": 1, "page_size": MAX_PAGE_SIZE},
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
