"""SlidingWindowRateLimiter 的窗口语义与内存回收测试。

key 由客户端可控（秒传按 file_hash 限流），若不回收，
每个新哈希都会在本进程生命周期内永久占用一个 dict 条目。
"""
import pytest

from app.repository import rate_limiter as rate_limiter_module
from app.repository.rate_limiter import SlidingWindowRateLimiter


class TestWindowSemantics:
    def test_allow_within_limit_then_blocked(self):
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
        assert limiter.allow("k") is True
        assert limiter.allow("k") is True
        assert limiter.allow("k") is False

    def test_keys_are_isolated(self):
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60)
        assert limiter.allow("a") is True
        assert limiter.allow("b") is True
        assert limiter.allow("a") is False

    def test_window_expiry_frees_capacity(self, monkeypatch):
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=10)
        assert limiter.allow("a") is True
        assert limiter.allow("a") is False

        real_monotonic = rate_limiter_module.time.monotonic
        monkeypatch.setattr(rate_limiter_module.time, "monotonic", lambda: real_monotonic() + 11)
        assert limiter.allow("a") is True


class TestIdleKeyEviction:
    def test_manual_eviction_removes_all_idle_keys(self, monkeypatch):
        limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=10)
        for index in range(200):
            limiter.allow(f"hash:{index}")
        assert limiter.tracked_keys == 200

        real_monotonic = rate_limiter_module.time.monotonic
        monkeypatch.setattr(rate_limiter_module.time, "monotonic", lambda: real_monotonic() + 11)

        assert limiter.evict_idle_keys() == 200
        assert limiter.tracked_keys == 0

    def test_eviction_reports_only_idle_keys(self):
        limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=0)
        limiter.allow("a")
        limiter.allow("b")
        assert limiter.evict_idle_keys() == 2

    def test_amortized_sweep_runs_without_manual_call(self, monkeypatch):
        """跨过 SWEEP_INTERVAL 边界时自动回收，不依赖外部调用。

        时间线：先在窗口 1 填旧批次，再把时钟推进到窗口 2 填新 key；
        在窗口 2 内跨过扫描边界时，旧批次应被整批回收。
        """
        interval = SlidingWindowRateLimiter.SWEEP_INTERVAL
        limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=10)
        base = rate_limiter_module.time.monotonic()

        # 记录扫描是否真的被自动触发过
        sweep_calls = []
        original_evict = limiter.evict_idle_keys

        def recording_evict(now=None):
            removed = original_evict(now)
            sweep_calls.append(removed)
            return removed

        monkeypatch.setattr(limiter, "evict_idle_keys", recording_evict)

        # 窗口 1：填入旧批次
        monkeypatch.setattr(rate_limiter_module.time, "monotonic", lambda: base)
        for index in range(10):
            limiter.allow(f"old:{index}")

        # 窗口 2：时钟前进 100s（远超 window=10s），旧批次全部空闲
        monkeypatch.setattr(rate_limiter_module.time, "monotonic", lambda: base + 100)
        for index in range(interval):
            limiter.allow(f"new:{index}")

        assert sweep_calls, "crossing the SWEEP_INTERVAL boundary did not trigger an automatic sweep"
        assert sum(sweep_calls) >= 10, f"automatic sweep did not reclaim old batches: {sweep_calls}"

        remaining = set(limiter._events)
        assert not any(key.startswith("old:") for key in remaining), (
            f"old keys were not reclaimed: {[key for key in remaining if key.startswith('old:')]}"
        )
        assert all(key.startswith("new:") for key in remaining)
