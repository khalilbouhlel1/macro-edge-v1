"""Rate limiting: token buckets per minute, counters per day, per provider/model.

The store is injectable: Redis in production (shared by worker processes),
in-memory in tests. The clock is injectable so tests never sleep.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from redis.asyncio import Redis


def _limit(raw: Any) -> int | None:
    if raw is None or raw == "FILL":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class Limits:
    rpm: int | None = None
    rpd: int | None = None
    tpm: int | None = None
    tpd: int | None = None

    @classmethod
    def from_config(cls, limits: Mapping[str, Any] | None) -> Limits:
        values = limits or {}
        return cls(
            rpm=_limit(values.get("rpm")),
            rpd=_limit(values.get("rpd")),
            tpm=_limit(values.get("tpm")),
            tpd=_limit(values.get("tpd")),
        )


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    wait_seconds: float = 0.0
    reason: str | None = None


class LimiterStore(Protocol):
    async def get_bucket(self, key: str) -> tuple[float, float] | None: ...
    async def set_bucket(self, key: str, tokens: float, updated_at: float) -> None: ...
    async def get_counter(self, key: str) -> int: ...
    async def incr_counter(self, key: str, amount: int, ttl_seconds: int) -> int: ...


class InMemoryLimiterStore:
    """For tests and single-process runs."""

    def __init__(self) -> None:
        self.buckets: dict[str, tuple[float, float]] = {}
        self.counters: dict[str, int] = {}

    async def get_bucket(self, key: str) -> tuple[float, float] | None:
        return self.buckets.get(key)

    async def set_bucket(self, key: str, tokens: float, updated_at: float) -> None:
        self.buckets[key] = (tokens, updated_at)

    async def get_counter(self, key: str) -> int:
        return self.counters.get(key, 0)

    async def incr_counter(self, key: str, amount: int, ttl_seconds: int) -> int:
        self.counters[key] = self.counters.get(key, 0) + amount
        return self.counters[key]


class RedisLimiterStore:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def get_bucket(self, key: str) -> tuple[float, float] | None:
        raw = await self.redis.get(key)
        if raw is None:
            return None
        tokens, updated = str(raw).split(":")
        return float(tokens), float(updated)

    async def set_bucket(self, key: str, tokens: float, updated_at: float) -> None:
        await self.redis.set(key, f"{tokens}:{updated_at}", ex=120)

    async def get_counter(self, key: str) -> int:
        return int(await self.redis.get(key) or 0)

    async def incr_counter(self, key: str, amount: int, ttl_seconds: int) -> int:
        value = await self.redis.incrby(key, amount)
        if value == amount:
            await self.redis.expire(key, ttl_seconds)
        return value


class RateLimiter:
    def __init__(
        self,
        store: LimiterStore,
        *,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.store = store
        self._clock = clock
        self._wall_clock = wall_clock
        self._lock = asyncio.Lock()

    async def acquire(
        self,
        *,
        provider: str,
        model: str,
        limits: Limits,
        estimated_tokens: int = 0,
    ) -> LimitDecision:
        async with self._lock:
            now = self._clock()
            wall = self._wall_clock()
            day = wall.strftime("%Y-%m-%d")
            ttl = self._seconds_until_midnight(wall)
            base = f"rl:{provider}:{model}"

            used_requests = await self.store.get_counter(f"{base}:req:{day}")
            used_tokens = await self.store.get_counter(f"{base}:tok:{day}")
            if limits.rpd is not None and used_requests + 1 > limits.rpd:
                return LimitDecision(False, reason=f"{provider}/{model}: daily request limit")
            if limits.tpd is not None and used_tokens + estimated_tokens > limits.tpd:
                return LimitDecision(False, reason=f"{provider}/{model}: daily token limit")

            wait = await self._consume(f"{base}:req", limits.rpm, 1.0, now)
            if wait > 0:
                return LimitDecision(
                    False, wait_seconds=wait, reason=f"{provider}/{model}: requests per minute"
                )
            wait = await self._consume(f"{base}:tok", limits.tpm, float(estimated_tokens), now)
            if wait > 0:
                return LimitDecision(
                    False, wait_seconds=wait, reason=f"{provider}/{model}: tokens per minute"
                )

            if limits.rpd is not None:
                await self.store.incr_counter(f"{base}:req:{day}", 1, ttl)
            if limits.tpd is not None:
                await self.store.incr_counter(f"{base}:tok:{day}", estimated_tokens, ttl)
            return LimitDecision(True)

    async def _consume(self, key: str, capacity: int | None, cost: float, now: float) -> float:
        """Token bucket. Returns 0 when consumed, else the seconds to wait."""
        if capacity is None:
            return 0.0
        state = await self.store.get_bucket(key)
        if state is None:
            tokens, updated = float(capacity), now
        else:
            tokens, updated = state
            tokens = min(float(capacity), tokens + (now - updated) * capacity / 60.0)
        if tokens < cost:
            return (cost - tokens) * 60.0 / capacity
        await self.store.set_bucket(key, tokens - cost, now)
        return 0.0

    @staticmethod
    def _seconds_until_midnight(now: datetime) -> int:
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return max(1, int((tomorrow - now).total_seconds()))
