from __future__ import annotations

from pydantic import BaseModel

from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.client import ChatClient
from app.llm.errors import (
    BudgetExceeded,
    ModelUnavailable,
    ProviderError,
    RouteExhausted,
)
from app.llm.limiter import LimitDecision
from app.llm.router import Router
from tests.fakes import FakeChatClient, make_routes, make_settings

OK_JSON = '{"ok": true}'
MESSAGES = [{"role": "user", "content": "hello"}]


class Ok(BaseModel):
    ok: bool


class StubLimiter:
    def __init__(self, decisions: list[LimitDecision] | None = None) -> None:
        self.decisions = list(decisions or [])

    async def acquire(self, **kwargs) -> LimitDecision:
        return self.decisions.pop(0) if self.decisions else LimitDecision(True)


def make_router(
    routes,
    clients: list[ChatClient],
    *,
    limiter=None,
    budget: RunBudget | None = None,
    probe_modes=None,
    disabled_routes=None,
    settings=None,
) -> Router:
    return Router(
        routes,
        settings or make_settings(groq_api_key="test-key"),
        client_factory=lambda provider: clients.pop(0),
        limiter=limiter or StubLimiter(),
        breaker=CircuitBreaker(),
        budget=budget or RunBudget(max_calls=10, max_tokens=10_000),
        probe_modes=probe_modes,
        disabled_routes=disabled_routes,
        sleep=lambda seconds: None,
    )


async def test_rate_limited_route_falls_back_and_is_marked_degraded() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a"), ("groq", "model-b")]})
    limiter = StubLimiter(
        [LimitDecision(False, reason="groq/model-a: requests per minute"), LimitDecision(True)]
    )
    client = FakeChatClient([OK_JSON])
    router = make_router(routes, [client], limiter=limiter)

    result = await router.complete("news_intelligence", MESSAGES, contract=Ok)

    assert result.route.route_index == 1
    assert "requests per minute" in (result.route.fallback_reason or "")
    assert result.degraded
    assert client.calls[0]["model"] == "model-b"


async def test_provider_failure_falls_back_to_the_next_route() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a"), ("groq", "model-b")]})
    failing = FakeChatClient([ProviderError("boom")])
    working = FakeChatClient([OK_JSON])
    router = make_router(routes, [failing, working])

    result = await router.complete("news_intelligence", MESSAGES, contract=Ok)

    assert result.route.route_index == 1
    assert "boom" in (result.route.fallback_reason or "")


async def test_malformed_output_is_repaired_within_two_attempts() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    client = FakeChatClient(["not json at all", OK_JSON])
    router = make_router(routes, [client])

    result = await router.complete("news_intelligence", MESSAGES, contract=Ok)

    assert result.parsed is not None and result.parsed.ok is True
    assert len(client.calls) == 2
    assert client.calls[1]["messages"][-1]["role"] == "user"
    assert "did not match the required JSON contract" in client.calls[1]["messages"][-1]["content"]


async def test_unparseable_after_repair_moves_to_the_next_route() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a"), ("groq", "model-b")]})
    broken = FakeChatClient(["bad", "still bad"])
    working = FakeChatClient([OK_JSON])
    router = make_router(routes, [broken, working])

    result = await router.complete("news_intelligence", MESSAGES, contract=Ok)

    assert result.route.route_index == 1
    assert len(broken.calls) == 2


async def test_all_routes_failing_raises_with_reasons() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    router = make_router(routes, [FakeChatClient([ProviderError("boom")])])

    try:
        await router.complete("news_intelligence", MESSAGES)
    except RouteExhausted as error:
        assert "all routes failed" in str(error)
        assert "boom" in str(error)
    else:  # pragma: no cover
        raise AssertionError("expected RouteExhausted")


async def test_vanished_model_disables_the_route() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    disabled: set[str] = set()
    router = make_router(
        routes, [FakeChatClient([ModelUnavailable("gone")])], disabled_routes=disabled
    )

    try:
        await router.complete("news_intelligence", MESSAGES)
    except RouteExhausted:
        pass
    assert "groq/model-a" in disabled


async def test_missing_key_skips_the_route() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    router = make_router(routes, [], settings=make_settings(groq_api_key=None))

    try:
        await router.complete("news_intelligence", MESSAGES)
    except RouteExhausted as error:
        assert "no API key" in str(error)
    else:  # pragma: no cover
        raise AssertionError("expected RouteExhausted")


async def test_budget_stops_the_repair_attempt() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    router = make_router(
        routes,
        [FakeChatClient(["bad", OK_JSON])],
        budget=RunBudget(max_calls=1, max_tokens=10_000),
    )

    try:
        await router.complete("news_intelligence", MESSAGES, contract=Ok)
    except BudgetExceeded:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected BudgetExceeded")


async def test_probe_mode_selects_response_format() -> None:
    routes = make_routes({"news_intelligence": [("groq", "model-a")]})
    client = FakeChatClient([OK_JSON])
    router = make_router(routes, [client], probe_modes={"groq/model-a": "schema"})

    await router.complete("news_intelligence", MESSAGES, contract=Ok)

    assert client.calls[0]["response_format"]["type"] == "json_schema"
