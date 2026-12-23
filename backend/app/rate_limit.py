"""In-memory sliding-window rate limiter for sensitive FastAPI endpoints."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

from app.config import get_settings

_MAX_TRACKED_BUCKETS = 10_000


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._buckets) > _MAX_TRACKED_BUCKETS:
                stale_keys = [
                    k for k, q in self._buckets.items() if not q or q[-1] <= cutoff
                ]
                for k in stale_keys:
                    del self._buckets[k]
                if len(self._buckets) > _MAX_TRACKED_BUCKETS:
                    self._buckets.clear()

            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please try again shortly.",
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowLimiter()


def get_client_ip(request: Request) -> str:
    """Extract client IP, honoring the left-most X-Forwarded-For address behind reverse proxies."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        first_hop = forwarded.split(",")[0].strip()
        if first_hop:
            return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(
    scope: str,
    limit_getter: Callable[[], int],
    window_seconds: int = 60,
) -> Callable[[Request], None]:
    """Build a FastAPI dependency enforcing a per-IP sliding-window rate limit."""

    def _enforce(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        client_ip = get_client_ip(request)
        rate_limiter.check(
            key=f"{scope}:{client_ip}",
            limit=limit_getter(),
            window_seconds=window_seconds,
        )

    return _enforce
