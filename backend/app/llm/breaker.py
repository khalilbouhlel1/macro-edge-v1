"""Circuit breaker per route.

State is in-process for the MVP (one worker process runs the graph); the pause
is reported so it can be stored and shown.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class _Breaker:
    failures: int = 0
    opened_until: float = 0.0


class CircuitBreaker:
    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._clock = clock
        self._states: dict[str, _Breaker] = {}

    def is_open(self, key: str) -> bool:
        state = self._states.get(key)
        return state is not None and state.opened_until > self._clock()

    def record_failure(self, key: str) -> bool:
        """Returns True when this failure opened the breaker."""
        state = self._states.setdefault(key, _Breaker())
        state.failures += 1
        if state.failures >= self.failure_threshold and state.opened_until <= self._clock():
            state.opened_until = self._clock() + self.cooldown_seconds
            return True
        return False

    def record_success(self, key: str) -> None:
        self._states.pop(key, None)

    def paused_until(self, key: str) -> float | None:
        state = self._states.get(key)
        if state is None or state.opened_until <= self._clock():
            return None
        return state.opened_until
