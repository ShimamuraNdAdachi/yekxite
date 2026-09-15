from datetime import datetime, timezone

import pytest

from app.schema.article_row import ArticleRow


def _row(content: str | None = "abcdefghij") -> ArticleRow:
    now = datetime.now(timezone.utc)
    return ArticleRow(
        id=1,
        title="t",
        content=content,
        is_visible=True,
        created_at=now,
        updated_at=None,
    )


class TestArticleRowConstruction:
    def test_from_projection_accepts_positional_sequence(self):
        now = datetime.now(timezone.utc)
        row = ArticleRow.from_projection((7, "title", "body", False, now, None))
        assert row.id == 7
        assert row.title == "title"
        assert row.content == "body"
        assert row.is_visible is False
        assert row.created_at == now
        assert row.updated_at is None

    def test_named_and_positional_access_agree(self):
        row = _row()
        assert row.content == row[2]
        assert row.is_visible == row[3]

    def test_is_a_tuple_so_existing_unpacking_still_works(self):
        row = _row()
        assert isinstance(row, tuple)
        article_id, title, content, is_visible, created_at, updated_at = row
        assert (article_id, title, content, is_visible) == (1, "t", "abcdefghij", True)

    def test_wrong_arity_is_rejected(self):
        with pytest.raises(TypeError):
            ArticleRow.from_projection((1, "title"))
