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
from app.utils.id import encode_id
from test.utils import register_and_login

TEST_URL = f"/{API_URL}/{V1_URL}/{ARTICLE_URL}"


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
        assert isinstance(data["id"], int)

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
        encoded = encode_id(data["id"])

        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"]["title"] == "Show Me"

    def test_show_other_user_article_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        data = _create_article(test_client, token_a, title="Mine")
        encoded = encode_id(data["id"])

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
        encoded = encode_id(data["id"])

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
        encoded = encode_id(data["id"])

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
        encoded = encode_id(data["id"])

        res = test_client.post(f"{TEST_URL}/{ARTICLE_DELETE_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["success"] is True

    def test_delete_other_user_article_forbidden(self, test_client):
        _, token_a = register_and_login(test_client)
        data = _create_article(test_client, token_a, title="Mine")
        encoded = encode_id(data["id"])

        _, token_b = register_and_login(test_client)
        res = test_client.post(f"{TEST_URL}/{ARTICLE_DELETE_URL}", headers=_auth(token_b), params={"article_id": encoded})
        assert res.status_code == status.HTTP_403_FORBIDDEN


class TestArticleIdList:
    def test_all_id_contains_own_article(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="One")
        encoded = encode_id(data["id"])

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
        encoded = encode_id(data["id"])

        res = test_client.get(f"{TEST_URL}/{ARTICLE_PUBLIC_SHOW_URL}", params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        body = res.json()["data"]
        assert body["title"] == "Public Article"
        assert body["content"] == "full body"

    def test_public_show_hidden_article_returns_null(self, test_client):
        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Hidden Article", is_visible=False)
        encoded = encode_id(data["id"])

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
            f"{TEST_URL}/{ARTICLE_LIST_URL}", params={"content_max_length": 10, "page_size": 1000}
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


class TestArticleDetailReturnsFullContent:
    def test_detail_not_truncated(self, test_client):
        _, token = register_and_login(test_client)
        long_content = "C" * 500
        data = _create_article(test_client, token, title="Full Body", content=long_content, is_visible=True)
        encoded = encode_id(data["id"])

        res = test_client.get(f"{TEST_URL}/{ARTICLE_GET_URL}", headers=_auth(token), params={"article_id": encoded})
        assert res.status_code == status.HTTP_200_OK
        assert res.json()["data"]["content"] == long_content


class TestArticleEncryptedAtRest:
    def test_content_and_title_not_plaintext_in_db(self, test_client, db_session):
        from sqlalchemy import text

        _, token = register_and_login(test_client)
        data = _create_article(test_client, token, title="Secret Title", content="plaintext-secret-body")
        article_id = data["id"]

        row = db_session.exec(
            text("SELECT title, content, content_preview FROM article WHERE id = :id"),
            params={"id": article_id},
        ).first()
        assert row is not None

        stored_title, stored_content, stored_preview = row[0], row[1], row[2]
        assert "Secret Title" not in stored_title
        assert "plaintext-secret-body" not in stored_content
        assert "plaintext-secret-body" not in stored_preview
