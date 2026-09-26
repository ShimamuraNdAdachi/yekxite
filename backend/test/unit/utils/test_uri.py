import pytest

from app.utils.storage.uri import parse_storage_uri


class TestParseStorageUri:
    def test_bucket_and_object_key(self):
        assert parse_storage_uri("my-bucket/path/to/object") == ("my-bucket", "path/to/object")

    def test_object_key_without_slash(self):
        assert parse_storage_uri("no-slash-object") == ("", "no-slash-object")

    def test_empty_object_key(self):
        assert parse_storage_uri("my-bucket/") == ("my-bucket", "")

    @pytest.mark.parametrize("uri, expected", [
        ("", ("", "")),
        ("/only-slash", ("", "only-slash")),
    ])
    def test_edge_cases(self, uri, expected):
        # 断言具体取值：只断言 isinstance(str) 对任何返回字符串的实现都会通过
        assert parse_storage_uri(uri) == expected
