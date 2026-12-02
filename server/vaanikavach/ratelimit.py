"""Fixed-window rate limiting. Redis when configured (shared by all workers), in-process otherwise."""
from __future__ import annotations

import threading
import time

from fastapi import HTTPException

from .settings import get_settings


class RateLimiter:
    def __init__(self, redis_url: str = "") -> None:
        self._mem: dict[str, tuple[int, int]] = {}
        self._lock = threading.Lock()
        self._redis = None
        if redis_url:
            import redis

            self._redis = redis.Redis.from_url(redis_url, socket_timeout=2)

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        """Count one request. False when the limit for the current window is exceeded."""
        bucket = int(time.time() // window_s)
        if self._redis is not None:
            try:
                k = f"vk:rl:{key}:{bucket}"
                n = self._redis.incr(k)
                if n == 1:
                    self._redis.expire(k, window_s + 5)
                return n <= limit
            except Exception:
                pass                                   # Redis down: fall back to local counting
        with self._lock:
            b, n = self._mem.get(key, (bucket, 0))
            n = n + 1 if b == bucket else 1
            self._mem[key] = (bucket, n)
            if len(self._mem) > 50_000:
                self._mem = {k: v for k, v in self._mem.items() if v[0] == bucket}
            return n <= limit


_limiter: RateLimiter | None = None


def limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter(get_settings().redis_url)
    return _limiter


def reset() -> None:
    global _limiter
    _limiter = None


def check(key: str, limit: int, window_s: int = 60) -> None:
    if not limiter().hit(key, limit, window_s):
        raise HTTPException(429, "rate limit exceeded: slow down and try again shortly", headers={"Retry-After": str(window_s)})
