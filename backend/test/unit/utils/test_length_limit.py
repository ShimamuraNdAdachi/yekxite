import pytest

from app.constant.value.article import TRANSFER_CONTENT_MAX_LENGTH
from app.utils.length_limit import ensure_valid_length


class TestEnsureValidLength:
    @pytest.mark.parametrize(
        ("max_length", "upper_bound"),
        [
            (1, 100),
            (1, 1),
            (50, 100),
            (100, 100),
            (10000, 10000),
        ],
    )
    def test_in_range_keeps_value(self, max_length, upper_bound):
        assert ensure_valid_length(max_length, upper_bound=upper_bound) == max_length

    @pytest.mark.parametrize("max_length", [0, -1, -100])
    def test_below_lower_bound_falls_back_to_upper_bound(self, max_length):
        assert ensure_valid_length(max_length, upper_bound=100) == 100

    @pytest.mark.parametrize("max_length", [101, 1000, 10**9])
    def test_above_upper_bound_falls_back_to_upper_bound(self, max_length):
        assert ensure_valid_length(max_length, upper_bound=100) == 100

    @pytest.mark.parametrize(
        ("max_length", "expected"),
        [
            (-1, 1),
            (0, 1),
            (1, 1),
            (2, 1),
        ],
    )
    def test_upper_bound_of_one(self, max_length, expected):
        assert ensure_valid_length(max_length, upper_bound=1) == expected

    def test_upper_bound_is_keyword_only(self):
        with pytest.raises(TypeError):
            ensure_valid_length(50, 100)  # type: ignore[misc]

    @pytest.mark.parametrize("max_length", [1, 50, TRANSFER_CONTENT_MAX_LENGTH])
    def test_with_transfer_content_upper_bound(self, max_length):
        assert (
            ensure_valid_length(max_length, upper_bound=TRANSFER_CONTENT_MAX_LENGTH) == max_length
        )

    def test_never_exceeds_upper_bound(self):
        upper_bound = TRANSFER_CONTENT_MAX_LENGTH
        for max_length in (-10**9, -1, 0, 1, 50, upper_bound, upper_bound + 1, 10**9):
            result = ensure_valid_length(max_length, upper_bound=upper_bound)
            assert 1 <= result <= upper_bound
