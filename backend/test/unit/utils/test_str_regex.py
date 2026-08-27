import pytest

from app.utils.str_regex import check_user_unique_identifier


class TestCheckUserUniqueIdentifier:
    @pytest.mark.parametrize("value", ["abc", "a1_b", "Alice_2026", "a"])
    def test_username(self, value):
        assert check_user_unique_identifier(value) == "user_name"

    @pytest.mark.parametrize("value", ["user@example.com", "a.b+c@sub.domain.org"])
    def test_email(self, value):
        assert check_user_unique_identifier(value) == "email"

    @pytest.mark.parametrize("value", ["1abc", "has space", "a@b", "@example.com", "a_b@", ""])
    def test_invalid(self, value):
        assert check_user_unique_identifier(value) is None
