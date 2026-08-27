import hashlib

import pytest

from app.utils.file import (
    get_file_md5,
    is_valid_filename,
    is_valid_dirname,
    read_small_file_safe,
    save_file_by_bytes,
)
from app.exception.errors import ReadFileError


class TestGetFileMd5:
    def test_known_content(self, tmp_path):
        path = tmp_path / "a.txt"
        path.write_bytes(b"hello world")
        expected = hashlib.md5(b"hello world").hexdigest()
        assert get_file_md5(path) == expected

    def test_empty_file(self, tmp_path):
        path = tmp_path / "empty.bin"
        path.write_bytes(b"")
        assert get_file_md5(path) == hashlib.md5(b"").hexdigest()


class TestIsValidFilename:
    @pytest.mark.parametrize("name", ["a.txt", "report_2026.pdf", "photo 01.png", "a" * 100])
    def test_valid(self, name):
        assert is_valid_filename(name) is True

    @pytest.mark.parametrize("name", ["", "   ", None])
    def test_empty(self, name):
        assert is_valid_filename(name) is False

    def test_too_long(self):
        assert is_valid_filename("a" * 101) is False

    @pytest.mark.parametrize("name", ["a/b.txt", "a\\b.txt", "a:b.txt", "a*b.txt", 'a"b.txt', "a<b.txt", "a>b.txt", "a|b.txt", "a?b.txt"])
    def test_invalid_chars(self, name):
        assert is_valid_filename(name) is False

    @pytest.mark.parametrize("name", ["a.txt ", " a.txt", "a.txt."])
    def test_leading_trailing_space_or_dot(self, name):
        assert is_valid_filename(name) is False

    @pytest.mark.parametrize("name", ["CON", "con.txt", "PRN", "com1", "COM1.txt", "lpt9.tar.gz"])
    def test_windows_reserved(self, name):
        assert is_valid_filename(name) is False

    @pytest.mark.parametrize("name", [".", ".."])
    def test_relative_path_indicators(self, name):
        assert is_valid_filename(name) is False


class TestIsValidDirname:
    @pytest.mark.parametrize("name", ["docs", "my folder", "a" * 255])
    def test_valid(self, name):
        assert is_valid_dirname(name) is True

    @pytest.mark.parametrize("name", ["", "   ", None])
    def test_empty(self, name):
        assert is_valid_dirname(name) is False

    def test_too_long(self):
        assert is_valid_dirname("a" * 256) is False

    @pytest.mark.parametrize("name", ["a/b", "a\\b", "a:b", "a*b", 'a"b', "a<b", "a>b", "a|b", "a?b"])
    def test_invalid_chars(self, name):
        assert is_valid_dirname(name) is False

    @pytest.mark.parametrize("name", ["docs ", " docs", "docs."])
    def test_leading_trailing_space_or_dot(self, name):
        assert is_valid_dirname(name) is False

    @pytest.mark.parametrize("name", ["CON", "con", "PRN", "com1", "LPT1"])
    def test_windows_reserved(self, name):
        assert is_valid_dirname(name) is False

    @pytest.mark.parametrize("name", [".", ".."])
    def test_relative_path_indicators(self, name):
        assert is_valid_dirname(name) is False


class TestReadSmallFileSafe:
    def test_read_small_file(self, tmp_path):
        path = tmp_path / "small.txt"
        path.write_bytes(b"abc")
        assert read_small_file_safe(path) == b"abc"

    def test_read_oversized_file_raises(self, tmp_path):
        path = tmp_path / "big.bin"
        path.write_bytes(b"x" * (100 * 1024 + 1))
        with pytest.raises(ReadFileError):
            read_small_file_safe(path)

    def test_read_missing_file_raises(self, tmp_path):
        with pytest.raises(ReadFileError):
            read_small_file_safe(tmp_path / "nope.txt")


class TestSaveFileByBytes:
    def test_write_and_read_back(self, tmp_path):
        path = tmp_path / "out.bin"
        save_file_by_bytes(b"payload", path)
        assert path.read_bytes() == b"payload"
