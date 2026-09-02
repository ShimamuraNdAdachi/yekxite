import pytest

from app.utils.storage.object_key import ObjectKeyBuilder
from app.enum.storage_scene import UploadScene


class TestObjectKeyBuilder:
    def test_build_structure(self):
        key = ObjectKeyBuilder.build(user_id=12, scene=UploadScene.DRIVE_FILE)
        parts = key.split("/")
        assert parts[0] == "user"
        assert parts[1] == "12"
        assert parts[2] == "drive_file"
        assert len(parts[3]) == 32  # uuid4 hex

    def test_parse_roundtrip(self):
        key = ObjectKeyBuilder.build(user_id=3, scene=UploadScene.DRIVE_FILE)
        user_id, scene, token = ObjectKeyBuilder.parse(key)
        assert user_id == "3"
        assert scene == "drive_file"
        assert len(token) == 32

    @pytest.mark.parametrize("key", ["user/1/drive_file", "x/1/drive_file/abc", "user/1/drive_file/abc/extra"])
    def test_parse_invalid(self, key):
        with pytest.raises(ValueError):
            ObjectKeyBuilder.parse(key)
