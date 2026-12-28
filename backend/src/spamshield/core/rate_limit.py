"""Fixed-window rate limits, shared between processes through Redis."""

from __future__ import annotations

import ipaddress
import logging
import math
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import redis
from fastapi import Request, Response
from redis.backoff import NoBackoff
from redis.retry import Retry

from spamshield.core.config import get_settings
from spamshield.core.errors import ApiError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    reset_after: int


class RateLimiter:
    """Count requests per client. If Redis is down, each process counts on its own."""

    def __init__(self, client: redis.Redis, clock: Callable[[], float] = time.time) -> None:
        self._redis = client
        self._clock = clock
        self._local: Counter[str] = Counter()
        self._local_window = -1
        self._lock = threading.Lock()

    def hit(self, scope: str, client: str, limit: int, window_seconds: int) -> RateLimitResult:
        now = self._clock()
        window = int(now // window_seconds)
        key = f"spamshield:ratelimit:{scope}:{client}:{window}"
        try:
            with self._redis.pipeline() as pipeline:
                pipeline.incr(key)
                pipeline.expire(key, window_seconds)
                count = int(pipeline.execute()[0])
        except redis.RedisError as exc:
            logger.warning("Redis is unavailable, counting requests locally", extra={"error": str(exc)})
            count = self._hit_locally(key, window)
        return RateLimitResult(
            allowed=count <= limit,
            remaining=max(limit - count, 0),
            reset_after=max(math.ceil((window + 1) * window_seconds - now), 1),
        )

    def _hit_locally(self, key: str, window: int) -> int:
        with self._lock:
            if window != self._local_window:
                self._local.clear()
                self._local_window = window
            self._local[key] += 1
            return self._local[key]


def client_key(address: str | None) -> str:
    """Identify a client by address. One IPv6 user controls a whole /64, so count that."""
    if address is None:
        return "unknown"
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address
    if isinstance(parsed, ipaddress.IPv4Address):
        return str(parsed)
    if parsed.ipv4_mapped:
        return str(parsed.ipv4_mapped)
    return str(ipaddress.ip_network((parsed, 64), strict=False))


def connect_redis(url: str) -> redis.Redis:
    """Create a client that gives up quickly, so that an outage does not hold requests up.

    The library retries for several seconds by default. Rate limits have a local fallback instead.
    """
    return redis.Redis.from_url(
        url, socket_connect_timeout=0.5, socket_timeout=0.5, retry=Retry(NoBackoff(), retries=0)
    )


@lru_cache
def get_redis() -> redis.Redis:
    """Return this process's Redis client."""
    return connect_redis(get_settings().redis_url)


@lru_cache
def get_rate_limiter() -> RateLimiter:
    return RateLimiter(get_redis())


def limit_detections(request: Request, response: Response) -> None:
    """Dependency that applies the per-minute limit for analyses."""
    limit = get_settings().detection_requests_per_minute
    client = client_key(request.client.host if request.client else None)
    result = get_rate_limiter().hit("detections", client, limit, window_seconds=60)
    headers = {
        "RateLimit-Limit": str(limit),
        "RateLimit-Remaining": str(result.remaining),
        "RateLimit-Reset": str(result.reset_after),
    }
    if not result.allowed:
        raise ApiError(
            429,
            "rate_limited",
            f"Too many requests. Try again in {result.reset_after} seconds.",
            headers=headers | {"Retry-After": str(result.reset_after)},
        )
    response.headers.update(headers)
