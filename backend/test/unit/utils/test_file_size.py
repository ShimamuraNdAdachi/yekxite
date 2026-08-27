import pytest

from app.utils.file_size import FileSize


class TestFileSize:
    @pytest.mark.parametrize(
        ("size", "unit", "expected_bytes"),
        [
            (1, "B", 1),
            (1, "KB", 1024),
            (1, "MB", 1024 ** 2),
            (1, "GB", 1024 ** 3),
            (1, "TB", 1024 ** 4),
            (2, "KB", 2048),
        ],
    )
    def test_unit_conversion(self, size, unit, expected_bytes):
        assert FileSize(size, unit).bytes == expected_bytes

    def test_case_insensitive_unit(self):
        assert FileSize(1, "kb").bytes == 1024

    def test_float_size(self):
        assert FileSize(1.5, "KB").bytes == 1536

    def test_invalid_unit_raises(self):
        with pytest.raises(ValueError):
            FileSize(1, "XB")

    def test_gt(self):
        assert FileSize(1, "KB") > FileSize(500, "B")
        assert FileSize(1, "KB") > 500

    def test_lt(self):
        assert FileSize(1, "KB") < FileSize(1, "MB")

    def test_eq(self):
        assert FileSize(1, "KB") == FileSize(1024, "B")
        assert FileSize(1024, "B") == 1024

    def test_ne(self):
        assert FileSize(1, "KB") != FileSize(1, "MB")

    def test_ge_le(self):
        assert FileSize(1, "KB") >= FileSize(1024, "B")
        assert FileSize(1, "KB") <= FileSize(1024, "B")

    def test_properties(self):
        assert FileSize(1024).kb == 1
        assert FileSize(1024 ** 2).mb == 1
        assert FileSize(1024 ** 3).gb == 1

    @pytest.mark.parametrize(
        ("size", "expected"),
        [
            (1, "1 B"),
            (1024, "1.00 KB"),
            (1024 ** 2, "1.00 MB"),
            (1024 ** 3, "1.00 GB"),
        ],
    )
    def test_str(self, size, expected):
        assert str(FileSize(size)) == expected
