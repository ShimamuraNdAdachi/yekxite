from fastapi import status

from app.constant.url import (
    API_URL,
    V1_URL,
    ARTICLE_URL,
    ARTICLE_LIST_URL,
    ARTICLE_CREATE_URL,
    ARTICLE_DELETE_URL,
    ARTICLE_MODIFY_URL,
    ARTICLE_GET_URL,
    GET_ALL_ARTICLE_ID_URL,
    ARTICLE_MY_LIST_URL,
    ARTICLE_PUBLIC_SHOW_URL,
)
from app.constant.value.article import PUBLIC_ARTICLE_CONTENT_MAX_LENGTH
from app.constant.value.page import MAX_PAGE_SIZE
from app.utils.id import decode_id
from test.utils import register_and_login

TEST_URL = f"/{API_URL}/{V1_URL}/{ARTICLE_URL}"

# page_size 现在统一受 MAX_PAGE_SIZE 约束，取足够大的合法值以覆盖本 module 创建的文章
FULL_PAGE = {"page_size": MAX_PAGE_SIZE}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _create_article(client, token, title="My Article", content="hello content", is_visible=True):
    res = client.post(
        f"{TEST_URL}/{ARTICLE_CREATE_URL}",
        headers=_auth(token),
        json={"title": title, "content": content, "is_visible": is_visible},
    )
    assert res.status_code == status.HTTP_201_CREATED, res.json()
    return res.json()["data"]


class TestCreateArticle:
    def test_create_success(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Hello")
        assert data["title"] == "Hello"
        assert data["content"] == "hello content"
        # create 必须在 API 边界返回加密后的字符串 id，而不是内部明文 int
        assert isinstance(data["id"], str) and data["id"]

    def test_create_does_not_leak_internal_columns(self, test_client):
        """响应体不得包含 content_preview / is_deleted 等内部列。"""
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="No Leak")
        assert "content_preview" not in data
        assert "is_deleted" not in data

    def test_created_id_is_usable_at_api_boundary(self, test_client):
        """create 返回的 id 必须能直接回传给其它接口（加密边界自洽）。"""
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Round Trip")

        res = test_client.get(
            f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": data["id"]}
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        assert res.json()["data"]["title"] == "Round Trip"

    def test_create_raw_int_id_rejected(self, test_client):
        """明文 int id 仍应被加密边界拒绝，证明返回的确实是加密串。"""
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Raw Int")

        res = test_client.get(
            f"{TEST_URL}/{ARTICLE_GET_URL}",
            headers=_auth(token),
            params={"article_id": decode_id(data["id"])},
        )
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_create_empty_title(self, test_client):
        _, token = register_and_login(test_client)
        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_CREATE_URL}",
            headers=_auth(token),
            json={"title": "", "content": "x", "is_visible": True},
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_requires_auth(self, test_client):
        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_CREATE_URL}",
            json={"title": "x", "content": "x", "is_visible": True},
        )
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


class TestListArticles:
    def test_list_contains_visible_article(self, test_client):
        _, token = register_and_login(test_client)
        _create_article(test_client, token, title="Visible One", is_visible=True)
        _create_article(test_client, token, title="Hidden One", is_visible=False)

        res = test_client.post(f"{TEST_URL}/{ARTICLE_LIST_URL}")
        assert res.status_code == status.HTTP_200_OK
        titles = [a["title"] for a in res.json()["data"]["items"]]
        assert "Visible One" in titles
        assert "Hidden One" not in titles

    def test_list_pagination(self, test_client):
        _, token = register_and_login(test_client)
        for i in range(3):
            _create_article(test_client, token, title=f"Public {i}", is_visible=True)

        res = test_client.post(f"{TEST_URL}/{ARTICLE_LIST_URL}", params={"page": 1, "page_size": 2})
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["total"] >= 3
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert len(data["items"]) == 2


class TestShowArticle:
    def test_show_own_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Show Me")
        encoded = data["id"]

        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"]["title"] == "Show Me"

    def test_show_other_user_article_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        data = _create_article(test_client, token_a, title="Mine")
        encoded = data["id"]

        _, token_b = register_and_login(test_client)
        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token_b), params={"article_id": encoded})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_show_invalid_id(self, test_client):
        _, token = register_and_login(test_client)
        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": "invalid"})
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestModifyArticle:
    def test_modify_own_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Old Title")
        encoded = data["id"]

        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_MODIFY_URL}",
            headers=_auth(token),
            json={"id": encoded, "title": "New Title", "content": "updated", "is_visible": True},
        )
        assert res.status_code == status.HTTP_200_OK

        show_res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert show_res.json()["data"]["title"] == "New Title"

    def test_modify_other_user_article_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        data = _create_article(test_client, token_a, title="Mine")
        encoded = data["id"]

        _, token_b = register_and_login(test_client)
        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_MODIFY_URL}",
            headers=_auth(token_b),
            json={"id": encoded, "title": "Hijack", "content": "x", "is_visible": True},
        )
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestDeleteArticle:
    def test_delete_own_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="To Delete")
        encoded = data["id"]

        res = test_client.post(f"{TEST_URL}/{ARTICLE_DELETE_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["success"] is True

        # 断言副作用：软删除后 detail 不再返回，也不再出现在"我的文章"里
        show = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert show.json()["data"] is None

        mine = test_client.get(f"{TEST_URL}/{ARTICLE_MY_LIST_URL}", headers=_auth(token))
        assert "To Delete" not in [item["title"] for item in mine.json()["data"]["items"]]

    def test_delete_other_user_article_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        data = _create_article(test_client, token_a, title="Mine")
        encoded = data["id"]

        _, token_b = register_and_login(test_client)
        res = test_client.post(f"{TEST_URL}/{ARTICLE_DELETE_URL}", headers=_auth(token_b), params={"article_id": encoded})
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestArticleIdList:
    def test_all_id_contains_own_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="One")
        encoded = data["id"]

        res = test_client.get(f"{TEST_URL}/{GET_ALL_ARTICLE_ID_URL}", headers=_auth(token))
        assert res.status_code == status.HTTP_200_OK
        assert encoded in res.json()["data"]


class TestMyArticles:
    def test_my_articles_contains_own(self, test_client):
        _, token = register_and_login(test_client)
        _create_article(test_client, token, title="Private Note", is_visible=False)

        res = test_client.get(f"{TEST_URL}/{ARTICLE_MY_LIST_URL}", headers=_auth(token), params={"content_max_length": 100})
        assert res.status_code == status.HTTP_200_OK
        titles = [a["title"] for a in res.json()["data"]["items"]]
        assert "Private Note" in titles

    def test_my_articles_pagination(self, test_client):
        _, token = register_and_login(test_client)
        for i in range(3):
            _create_article(test_client, token, title=f"Mine {i}", is_visible=False)

        res = test_client.get(f"{TEST_URL}/{ARTICLE_MY_LIST_URL}", headers=_auth(token), params={"page": 1, "page_size": 2})
        assert res.status_code == status.HTTP_200_OK
        data = res.json()["data"]
        assert data["total"] == 3
        assert data["page"] == 1
        assert data["page_size"] == 2
        assert len(data["items"]) == 2


class TestPublicShowArticle:
    def test_public_show_visible_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Public Article", content="full body", is_visible=True)
        encoded = data["id"]

        res = test_client.get(f"{TEST_URL}/{ARTICLE_PUBLIC_SHOW_URL}", params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        body = res.json()["data"]
        assert body["title"] == "Public Article"
        assert body["content"] == "full body"

    def test_public_show_hidden_article_returns_null(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Hidden Article", is_visible=False)
        encoded = data["id"]

        res = test_client.get(f"{TEST_URL}/{ARTICLE_PUBLIC_SHOW_URL}", params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"] is None

    def test_public_show_invalid_id(self, test_client):
        res = test_client.get(f"{TEST_URL}/{ARTICLE_PUBLIC_SHOW_URL}", params={"article_id": "invalid"})
        assert res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestListContentTruncation:
    def test_public_list_truncates_content(self, test_client):
        _, token = register_and_login(test_client)
        long_content = "A" * 500
        _create_article(test_client, token, title="Truncate Me", content=long_content, is_visible=True)

        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_LIST_URL}", params={"content_max_length": 10, **FULL_PAGE}
        )
        assert res.status_code == status.HTTP_200_OK
        mine = next(a for a in res.json()["data"]["items"] if a["title"] == "Truncate Me")
        assert mine["content"] == long_content[:10]

    def test_my_list_truncates_content(self, test_client):
        _, token = register_and_login(test_client)
        long_content = "B" * 5000
        _create_article(test_client, token, title="Private Long", content=long_content, is_visible=False)

        res = test_client.get(
            f"{TEST_URL}/{ARTICLE_MY_LIST_URL}", headers=_auth(token), params={"content_max_length": 100}
        )
        assert res.status_code == status.HTTP_200_OK
        mine = next(a for a in res.json()["data"]["items"] if a["title"] == "Private Long")
        assert mine["content"] == long_content[:100]

    def test_non_positive_content_max_length_is_clamped_not_emptied(self, test_client):
        """content_max_length=0/负数不是合法长度，应回落到上限，而不是把正文截成空串。"""
        _, token = register_and_login(test_client)
        content = "D" * 50
        _create_article(test_client, token, title="Zero Limit", content=content, is_visible=True)

        for bad_length in (0, -5):
            res = test_client.post(
                f"{TEST_URL}/{ARTICLE_LIST_URL}",
                params={"content_max_length": bad_length, **FULL_PAGE},
            )
            assert res.status_code == status.HTTP_200_OK, res.json()
            mine = next(a for a in res.json()["data"]["items"] if a["title"] == "Zero Limit")
            assert mine["content"] == content

    def test_content_max_length_above_upper_bound_is_clamped(self, test_client):
        """超大 content_max_length 应被夹到公开列表上限，而不是整段返回或截成空串。"""
        _, token = register_and_login(test_client)
        content = "E" * 500
        _create_article(test_client, token, title="Huge Limit", content=content, is_visible=True)

        res = test_client.post(
            f"{TEST_URL}/{ARTICLE_LIST_URL}",
            params={"content_max_length": 10 ** 9, **FULL_PAGE},
        )
        assert res.status_code == status.HTTP_200_OK, res.json()
        mine = next(a for a in res.json()["data"]["items"] if a["title"] == "Huge Limit")
        # 上限为 TRANSFER_CONTENT_MAX_LENGTH(100)：既不是 1e9 也不是空串
        assert mine["content"] == content[:PUBLIC_ARTICLE_CONTENT_MAX_LENGTH]


class TestArticleDetailReturnsFullContent:
    def test_detail_not_truncated(self, test_client):
        _, token = register_and_login(test_client)
        long_content = "C" * 500
        data = _create_article(test_client, token, title="Full Body", content=long_content, is_visible=True)
        encoded = data["id"]

        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"]["content"] == long_content


class TestArticleEncryptedAtRest:
    def test_content_and_title_not_plaintext_in_db(self, test_client, db_session):
        from sqlalchemy import text

        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Secret Title", content="plaintext-secret-body")
        article_id = data["id"]
        assert isinstance(article_id, str) and article_id

        row = db_session.exec(
            text("SELECT title, content, content_preview FROM article WHERE id = :id"),
            params={"id": decode_id(article_id)},
        ).first()
        assert row is not None

        stored_title, stored_content, stored_preview = row[0], row[1], row[2]
        assert "Secret Title" not in stored_title
        assert "plaintext-secret-body" not in stored_content
        assert "plaintext-secret-body" not in stored_preview
