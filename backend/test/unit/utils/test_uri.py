import pytest

from app.utils.storage.uri import parse_storage_uri


class TestParseStorageUri:
    def test_bucket_and_object_key(self):
        assert parse_storage_uri("my-bucket/path/to/object") == ("my-bucket", "path/to/object")

    def test_object_key_without_slash(self):
        assert parse_storage_uri("no-slash-object") == ("", "no-slash-object")

    def test_empty_object_key(self):
        assert parse_storage_uri("my-bucket/") == ("my-bucket", "")

    @pytest.mark.parametrize("uri", ["", "/only-slash"])
    def test_edge_cases(self, uri):
        source, object_key = parse_storage_uri(uri)
        assert isinstance(source, str)
        assert isinstance(object_key, str)
