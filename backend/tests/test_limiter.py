from __future__ import annotations

import pytest

from app.llm.limiter import InMemoryLimiterStore, Limits, RateLimiter


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


async def test_request_bucket_waits_then_refills() -> None:
    clock = Clock()
    limiter = RateLimiter(InMemoryLimiterStore(), clock=clock)
    limits = Limits(rpm=2)

    assert (await limiter.acquire(provider="p", model="m", limits=limits)).allowed
    assert (await limiter.acquire(provider="p", model="m", limits=limits)).allowed
    third = await limiter.acquire(provider="p", model="m", limits=limits)
    assert not third.allowed
    assert third.wait_seconds == pytest.approx(30.0)

    clock.advance(30)
    assert (await limiter.acquire(provider="p", model="m", limits=limits)).allowed


async def test_token_bucket_uses_estimated_tokens() -> None:
    clock = Clock()
    limiter = RateLimiter(InMemoryLimiterStore(), clock=clock)
    limits = Limits(tpm=100)

    assert (
        await limiter.acquire(provider="p", model="m", limits=limits, estimated_tokens=80)
    ).allowed
    decision = await limiter.acquire(provider="p", model="m", limits=limits, estimated_tokens=80)
    assert not decision.allowed
    assert decision.wait_seconds == pytest.approx(36.0)


async def test_daily_request_limit_is_refused_with_reason() -> None:
    clock = Clock()
    limiter = RateLimiter(InMemoryLimiterStore(), clock=clock)
    limits = Limits(rpd=1)

    assert (await limiter.acquire(provider="p", model="m", limits=limits)).allowed
    decision = await limiter.acquire(provider="p", model="m", limits=limits)
    assert not decision.allowed
    assert "daily request limit" in (decision.reason or "")


async def test_no_limits_never_blocks() -> None:
    limiter = RateLimiter(InMemoryLimiterStore())
    for _ in range(50):
        assert (await limiter.acquire(provider="p", model="m", limits=Limits())).allowed
