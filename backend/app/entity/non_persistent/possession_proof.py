from dataclasses import dataclass
from datetime import datetime, timezone

from app.enum.storage_scene import UploadScene


@dataclass
class PossessionProof:
    """秒传持有证明挑战：以 challenge_token 为 key 存于内存，单次有效、短 TTL。

    服务端在签发挑战时已从 OSS 读取抽样区间并算出 expected_hash，
    客户端需读本地文件同一区间，用 challenge_token 作盐重算哈希回传比对。
    """

    user_id: int
    file_hash: str
    file_name: str
    file_info: str | None
    scene: UploadScene
    context: dict | None
    expected_hash: str
    expires_at: datetime

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at
