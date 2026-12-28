"""Rate limits are shared through Redis and still apply when Redis is down."""

from __future__ import annotations

import time

import pytest
import redis

from spamshield.core.rate_limit import RateLimiter, client_key, connect_redis

pytestmark = pytest.mark.services


class _Clock:
    now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def test_requests_over_the_limit_are_refused_until_the_window_ends(clean_redis: redis.Redis) -> None:
    clock = _Clock()
    limiter = RateLimiter(clean_redis, clock=clock)
    results = [limiter.hit("test", "client", limit=2, window_seconds=60) for _ in range(3)]
    assert [r.allowed for r in results] == [True, True, False]
    assert [r.remaining for r in results] == [1, 0, 0]
    assert 0 < results[-1].reset_after <= 60

    clock.now += results[-1].reset_after
    assert limiter.hit("test", "client", limit=2, window_seconds=60).allowed


def test_processes_share_one_count_and_clients_do_not(clean_redis: redis.Redis) -> None:
    clock = _Clock()
    first, second = RateLimiter(clean_redis, clock=clock), RateLimiter(clean_redis, clock=clock)
    assert first.hit("test", "a", limit=1, window_seconds=60).allowed
    assert not second.hit("test", "a", limit=1, window_seconds=60).allowed
    assert second.hit("test", "b", limit=1, window_seconds=60).allowed


def test_counters_expire_so_addresses_are_not_kept(clean_redis: redis.Redis) -> None:
    RateLimiter(clean_redis).hit("test", "client", limit=2, window_seconds=60)
    keys = list(clean_redis.scan_iter("spamshield:ratelimit:*"))
    assert len(keys) == 1
    assert 0 < clean_redis.ttl(keys[0]) <= 60


def test_limits_still_apply_when_redis_is_unavailable() -> None:
    unreachable = connect_redis("redis://127.0.0.1:1/0")
    limiter = RateLimiter(unreachable, clock=_Clock())
    started = time.perf_counter()
    allowed = [limiter.hit("test", "client", limit=2, window_seconds=60).allowed for _ in range(3)]
    unreachable.close()
    assert allowed == [True, True, False]
    assert time.perf_counter() - started < 1, "an outage must not hold requests up with retries"


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("203.0.113.9", "203.0.113.9"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.9", "203.0.113.9"),
        ("testclient", "testclient"),
        (None, "unknown"),
    ],
)
def test_ipv6_clients_are_counted_by_network(address: str | None, expected: str) -> None:
    assert client_key(address) == expected
