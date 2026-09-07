from datetime import datetime, timezone

from app.entity.persistent.article import Article, make_content_preview
from app.schema.request.article_create import ArticleCreate
from app.schema.request.article_update import ArticleUpdate
from app.utils.id import encode_id
from app.constant.value.article import CONTENT_PREVIEW_LENGTH


class TestMakeContentPreview:
    def test_none(self):
        assert make_content_preview(None) is None

    def test_empty_string(self):
        assert make_content_preview("") == ""

    def test_short_content_unchanged(self):
        assert make_content_preview("short") == "short"

    def test_long_content_truncated(self):
        content = "a" * (CONTENT_PREVIEW_LENGTH + 100)
        preview = make_content_preview(content)
        assert len(preview) == CONTENT_PREVIEW_LENGTH
        assert preview == content[:CONTENT_PREVIEW_LENGTH]


class TestArticleFromCreate:
    def test_plaintext_in_memory(self):
        ac = ArticleCreate(title="标题", content="正文内容", is_visible=True)
        article = Article.from_article_create(ac, created_at=datetime.now(timezone.utc))
        assert article.title == "标题"
        assert article.content == "正文内容"
        assert article.content_preview == "正文内容"

    def test_preview_computed_from_long_content(self):
        long_content = "x" * (CONTENT_PREVIEW_LENGTH + 1)
        ac = ArticleCreate(title="t", content=long_content, is_visible=True)
        article = Article.from_article_create(ac, created_at=datetime.now(timezone.utc))
        assert len(article.content_preview) == CONTENT_PREVIEW_LENGTH


class TestArticleFromUpdate:
    def test_preview_recomputed(self):
        au = ArticleUpdate(id=encode_id(1), title="t", content="new content", is_visible=True)
        article = Article.from_article_update(au, updated_at=datetime.now(timezone.utc))
        assert article.id == 1
        assert article.content_preview == "new content"

    def test_preview_none_when_content_none(self):
        au = ArticleUpdate(id=encode_id(1), title="t", content=None, is_visible=True)
        article = Article.from_article_update(au, updated_at=datetime.now(timezone.utc))
        assert article.content_preview is None
