"""The router: ordered routes, fallback reasons, limits, breaker, budget, repair."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.config import ModelRoutes, ProviderConfig, Settings
from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.client import ChatClient, Completion
from app.llm.errors import (
    ModelUnavailable,
    ProviderError,
    RateLimited,
    RouteExhausted,
    StructuredOutputError,
)
from app.llm.limiter import Limits, RateLimiter
from app.llm.structured import parse_contract, repair_messages

MAX_REPAIR_ATTEMPTS = 2


@dataclass(frozen=True)
class RouteCall:
    provider: str
    model: str
    route_index: int
    fallback_reason: str | None
    probe_mode: str


@dataclass
class LLMResult:
    text: str
    parsed: BaseModel | None
    completion: Completion
    route: RouteCall

    @property
    def degraded(self) -> bool:
        return self.route.route_index > 0 or self.route.fallback_reason is not None


def route_key(provider: str, model: str) -> str:
    return f"{provider}/{model}"


class Router:
    def __init__(
        self,
        routes: ModelRoutes,
        settings: Settings,
        *,
        client_factory: Callable[[ProviderConfig], ChatClient],
        limiter: RateLimiter,
        breaker: CircuitBreaker,
        budget: RunBudget,
        probe_modes: Mapping[str, str] | None = None,
        disabled_routes: set[str] | None = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
        max_wait_seconds: float = 5.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.routes = routes
        self.settings = settings
        self.client_factory = client_factory
        self.limiter = limiter
        self.breaker = breaker
        self.budget = budget
        self.probe_modes = dict(probe_modes or {})
        self.disabled_routes = disabled_routes if disabled_routes is not None else set()
        self.sleep = sleep
        self.max_wait_seconds = max_wait_seconds
        self.clock = clock

    async def complete(
        self,
        agent_key: str,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        contract: type[BaseModel] | None = None,
        exclude_provider: str | None = None,
    ) -> LLMResult:
        routes = self.routes.agents.get(agent_key)
        if not routes:
            raise RouteExhausted(f"no routes configured for agent '{agent_key}'")

        keys = self.settings.provider_keys()
        reasons: list[str] = []
        for index, entry in enumerate(routes):
            provider = self.routes.providers[entry.provider]
            key = route_key(entry.provider, entry.model)
            if exclude_provider is not None and entry.provider == exclude_provider:
                reasons.append(f"{entry.provider}: excluded (author provider)")
                continue
            if provider.key_env not in keys:
                reasons.append(f"{entry.provider}: no API key")
                continue
            if key in self.disabled_routes:
                reasons.append(f"{key}: disabled by capability probe")
                continue
            if self.breaker.is_open(key):
                reasons.append(f"{key}: circuit open")
                continue

            decision = await self.limiter.acquire(
                provider=entry.provider,
                model=entry.model,
                limits=Limits.from_config(provider.limits),
                estimated_tokens=_estimate_tokens(messages),
            )
            if not decision.allowed:
                if decision.wait_seconds and decision.wait_seconds <= self.max_wait_seconds:
                    await self.sleep(decision.wait_seconds)
                else:
                    reasons.append(decision.reason or f"{key}: rate limited")
                    continue

            mode = self.probe_modes.get(key, "none")
            client = self.client_factory(provider)
            attempt_messages = messages
            for attempt in range(1, MAX_REPAIR_ATTEMPTS + 1):
                self.budget.charge_call()
                try:
                    completion = await client.complete(
                        model=entry.model,
                        messages=attempt_messages,
                        temperature=temperature,
                        response_format=_response_format(mode, contract),
                    )
                except RateLimited as error:
                    self.breaker.record_failure(key)
                    reasons.append(f"{key}: rate limited (429)")
                    if error.retry_after and error.retry_after <= self.max_wait_seconds:
                        await self.sleep(error.retry_after)
                    break
                except ModelUnavailable:
                    self.disabled_routes.add(key)
                    reasons.append(f"{key}: model unavailable")
                    break
                except ProviderError as error:
                    self.breaker.record_failure(key)
                    reasons.append(f"{key}: {error}")
                    break

                self.breaker.record_success(key)
                self.budget.charge_tokens(completion.total_tokens)
                route = RouteCall(
                    provider=entry.provider,
                    model=entry.model,
                    route_index=index,
                    fallback_reason="; ".join(reasons) if reasons else None,
                    probe_mode=mode,
                )
                if contract is None:
                    return LLMResult(
                        text=completion.text, parsed=None, completion=completion, route=route
                    )
                try:
                    parsed = parse_contract(completion.text, contract)
                except StructuredOutputError as error:
                    if attempt == MAX_REPAIR_ATTEMPTS:
                        reasons.append(f"{key}: unparseable output after {attempt} attempts")
                        break
                    attempt_messages = repair_messages(messages, completion.text, error)
                    continue
                return LLMResult(
                    text=completion.text, parsed=parsed, completion=completion, route=route
                )

        raise RouteExhausted("all routes failed: " + ("; ".join(reasons) or "no usable route"))


def _estimate_tokens(messages: list[dict[str, str]]) -> int:
    characters = sum(len(message.get("content", "")) for message in messages)
    return max(1, characters // 4)


def _response_format(mode: str, contract: type[BaseModel] | None) -> dict[str, object] | None:
    if contract is None:
        return None
    if mode == "schema":
        return {
            "type": "json_schema",
            "json_schema": {"name": contract.__name__, "schema": contract.model_json_schema()},
        }
    if mode == "json":
        return {"type": "json_object"}
    return None
