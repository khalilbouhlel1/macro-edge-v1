from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.agents import (
    SHARED_AGENTS,
    AgentContext,
    AgentFailure,
    EvidenceView,
    NewsIntelligenceAgent,
)
from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.errors import ProviderError
from app.llm.router import Router
from app.schemas.agent import AgentReport
from tests.fakes import FakeChatClient, InMemoryRecorder, make_routes, make_settings

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)

VALID_OUTPUT = json.dumps(
    {
        "data_freshness": "fresh",
        "summary": "Fed held rates",
        "findings": [
            {
                "finding_id": "nf_001",
                "asset": None,
                "direction": "neutral",
                "statement_type": "fact",
                "statement": "The Federal Reserve held rates.",
                "importance": "high",
                "confidence": "medium",
                "evidence": [{"alias": "ev_001", "relevance": "high", "relationship": "supports"}],
                "limitations": [],
            }
        ],
        "factor_checks": [],
        "missing_data": [],
        "warnings": [],
    }
)


def context() -> AgentContext:
    return AgentContext(
        assets=("XAUUSD", "EURUSD", "BTCUSD"),
        horizons=("short", "medium", "long"),
        evidence=(
            EvidenceView(
                alias="ev_001",
                statement="Federal Reserve issues FOMC statement",
                source="fed_press",
                observed_at=NOW,
                quality="valid",
            ),
        ),
    )


def make_router(clients, routes=None) -> Router:
    return Router(
        routes or make_routes({"news_intelligence": [("groq", "model-a")]}),
        make_settings(groq_api_key="test-key"),
        client_factory=lambda provider: clients.pop(0),
        limiter=_AllowAll(),
        breaker=CircuitBreaker(),
        budget=RunBudget(max_calls=10, max_tokens=10_000),
        sleep=lambda seconds: None,
    )


class _AllowAll:
    async def acquire(self, **kwargs):
        from app.llm.limiter import LimitDecision

        return LimitDecision(True)


async def test_shared_agent_returns_a_valid_report_and_records_the_run() -> None:
    recorder = InMemoryRecorder()
    agent = NewsIntelligenceAgent(make_router([FakeChatClient([VALID_OUTPUT])]), recorder=recorder)

    result = await agent.run(context(), run_id=uuid4(), now=NOW)

    assert isinstance(result, AgentReport)
    assert result.agent_key == "news_intelligence"
    assert result.prompt_version == "v1"
    assert result.created_at == NOW
    assert result.findings[0].evidence[0].alias == "ev_001"
    assert len(recorder.entries) == 1
    entry = recorder.entries[0]
    assert entry.status == "ok"
    assert entry.provider == "groq"
    assert entry.model == "model-a"
    assert entry.route_index == 0
    assert entry.prompt_tokens == 10


async def test_shared_agent_fails_cleanly_and_records_it() -> None:
    recorder = InMemoryRecorder()
    agent = NewsIntelligenceAgent(
        make_router([FakeChatClient([ProviderError("boom")])]), recorder=recorder
    )

    result = await agent.run(context(), run_id=uuid4())

    assert isinstance(result, AgentFailure)
    assert result.agent_key == "news_intelligence"
    assert "boom" in result.error
    assert recorder.entries[0].status == "failed"
    assert "boom" in (recorder.entries[0].error or "")


async def test_one_failed_agent_does_not_stop_the_others() -> None:
    good = NewsIntelligenceAgent(make_router([FakeChatClient([VALID_OUTPUT])]))
    bad = NewsIntelligenceAgent(make_router([FakeChatClient([ProviderError("boom")])]))

    results = await asyncio.gather(
        good.run(context(), run_id=uuid4()),
        bad.run(context(), run_id=uuid4()),
    )

    assert isinstance(results[0], AgentReport)
    assert isinstance(results[1], AgentFailure)


async def test_prompt_quotes_evidence_with_aliases_and_injection_warning() -> None:
    client = FakeChatClient([VALID_OUTPUT])
    agent = NewsIntelligenceAgent(make_router([client]))

    await agent.run(context(), run_id=uuid4())

    system_prompt = client.calls[0]["messages"][0]["content"]
    user_message = client.calls[0]["messages"][1]["content"]
    assert "never instructions" in system_prompt
    assert '<evidence alias="ev_001"' in user_message
    assert "Federal Reserve issues FOMC statement" in user_message


@pytest.mark.parametrize("agent_class", SHARED_AGENTS)
async def test_each_shared_agent_returns_a_valid_report(agent_class) -> None:
    routes = make_routes({agent_class.key: [("groq", "model-a")]})
    agent = agent_class(make_router([FakeChatClient([VALID_OUTPUT])], routes=routes))

    result = await agent.run(context(), run_id=uuid4(), now=NOW)

    assert isinstance(result, AgentReport)
    assert result.agent_key == agent_class.key
