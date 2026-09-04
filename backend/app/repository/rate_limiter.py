import time
from collections import defaultdict, deque

from app.core.config import Config


class SlidingWindowRateLimiter:
    """固定窗口大小、按 key 统计请求数的内存限流器（单进程）"""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        """返回该 key 是否允许本次请求；允许则记录一次。"""
        now = time.monotonic()
        dq = self._events[key]
        while dq and now - dq[0] >= self.window_seconds:
            dq.popleft()
        if len(dq) >= self.max_requests:
            return False
        dq.append(now)
        return True


_upload = Config.local_storage.upload

# 秒传命中限流：压制哈希 oracle 探测（按用户 / 按哈希）
instant_upload_user_limiter = SlidingWindowRateLimiter(
    max_requests=_upload.instant_upload_proof_max_attempts,
    window_seconds=_upload.instant_upload_proof_rate_window,
)
instant_upload_hash_limiter = SlidingWindowRateLimiter(
    max_requests=_upload.instant_upload_proof_max_attempts_per_hash,
    window_seconds=_upload.instant_upload_proof_rate_window,
)
