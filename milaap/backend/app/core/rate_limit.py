"""In-memory per-process token-bucket rate limiter (no external dependencies).

Limits are enforced per API worker process.
"""

import math
import threading
import time
from dataclasses import dataclass

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


class TokenBucketLimiter:
    """Thread-safe in-memory token bucket rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check(self, key: str, *, capacity: int, window_seconds: float = 60.0) -> tuple[bool, int]:
        now = time.monotonic()
        refill_rate = capacity / window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=float(capacity), last_refill=now)
                self._buckets[key] = bucket
            else:
                elapsed = max(0.0, now - bucket.last_refill)
                bucket.tokens = min(float(capacity), bucket.tokens + elapsed * refill_rate)
                bucket.last_refill = now

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return True, 0

            needed = 1.0 - bucket.tokens
            retry_after = max(1, math.ceil(needed / refill_rate))
            return False, retry_after


limiter = TokenBucketLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(key: str, *, capacity: int, window_seconds: float = 60.0) -> None:
    if not get_settings().rate_limit_enabled:
        return
    allowed, retry_after = limiter.check(key, capacity=capacity, window_seconds=window_seconds)
    if not allowed:
        raise AppError(
            "rate_limited",
            "Too many requests. Please wait before trying again.",
            429,
            details={"retry_after": retry_after},
        )
