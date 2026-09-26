import time
from collections import deque

from app.core.config import Config


class SlidingWindowRateLimiter:
    """滑动窗口限流器：按 key 统计窗口内的请求时间戳（单进程内存实现）。

    注意是**滑动**窗口（逐个剔除窗口外的旧时间戳），不是固定窗口计数器。
    """

    # 每处理这么多次请求做一次全量清理，摊销成本、避免每次 allow 都扫描全部 key
    SWEEP_INTERVAL = 256

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = {}
        self._calls_since_sweep = 0

    def allow(self, key: str) -> bool:
        """返回该 key 是否允许本次请求；允许则记录一次。"""
        now = time.monotonic()
        dq = self._events.get(key)
        if dq is None:
            dq = self._events[key] = deque()

        while dq and now - dq[0] >= self.window_seconds:
            dq.popleft()
        if len(dq) >= self.max_requests:
            return False
        dq.append(now)
        self._maybe_sweep(now)
        return True

    def _maybe_sweep(self, now: float) -> None:
        self._calls_since_sweep += 1
        if self._calls_since_sweep < self.SWEEP_INTERVAL:
            return
        self._calls_since_sweep = 0
        self.evict_idle_keys(now)

    def evict_idle_keys(self, now: float | None = None) -> int:
        """移除窗口内已无事件的 key，返回清除数量。

        key 由客户端可控（秒传按 file_hash 限流），若不回收，
        每个新哈希都会在本进程生命周期内永久占用一个 dict 条目。
        """
        moment = time.monotonic() if now is None else now
        idle = [
            key for key, dq in self._events.items()
            if not dq or moment - dq[-1] >= self.window_seconds
        ]
        for key in idle:
            del self._events[key]
        return len(idle)

    @property
    def tracked_keys(self) -> int:
        """当前跟踪的 key 数量（测试/观测用）。"""
        return len(self._events)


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
