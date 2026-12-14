from __future__ import annotations

import pytest

from app.data.rate_limit import RateLimiter


async def test_limiter_waits_after_the_window_is_full() -> None:
    now = [0.0]
    slept: list[float] = []

    def clock() -> float:
        return now[0]

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    limiter = RateLimiter(2, clock=clock, sleep=sleep)
    await limiter.acquire()
    await limiter.acquire()
    await limiter.acquire()

    assert slept == [pytest.approx(60.0)]


async def test_no_limit_never_sleeps() -> None:
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    limiter = RateLimiter(None, sleep=sleep)
    for _ in range(100):
        await limiter.acquire()

    assert slept == []
