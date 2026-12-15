from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.agents import (
    SPECIALISTS,
    AgentContext,
    AgentFailure,
    CryptoSpecialist,
    EvidenceView,
    ForexSpecialist,
    GoldSpecialist,
)
from app.config import Settings, load_model_routes
from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.errors import ProviderError
from app.llm.families import model_family
from app.llm.limiter import InMemoryLimiterStore, RateLimiter
from app.llm.router import Router
from app.schemas.agent import SpecialistReport
from tests.fakes import FakeChatClient, make_routes, make_settings

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
HORIZONS = ("short", "medium", "long")
FACTORS = ("rate_differential", "central_bank_divergence")


def context_for(asset: str, *, factors: tuple[str, ...] = FACTORS) -> AgentContext:
    return AgentContext(
        assets=(asset,),
        horizons=HORIZONS,
        evidence=(
            EvidenceView(
                alias="ev_001",
                statement=f"{asset} reference rate 1.0842",
                source="test_source",
                observed_at=NOW,
                quality="valid",
            ),
        ),
        factors=factors,
        critical_factors=factors[:1],
    )


def specialist_output(
    asset: str,
    *,
    horizons: tuple[str, ...] = HORIZONS,
    aliases: tuple[str, ...] = ("ev_001",),
    factors: tuple[str, ...] = FACTORS,
    factor_status: str = "neutral",
) -> str:
    return json.dumps(
        {
            "data_freshness": "fresh",
            "summary": "summary",
            "findings": [
                {
                    "finding_id": "fx_001",
                    "asset": asset,
                    "direction": "neutral",
                    "statement_type": "fact",
                    "statement": f"{asset} is at 1.0842.",
                    "importance": "high",
                    "confidence": "medium",
                    "evidence": [
                        {"alias": alias, "relevance": "high", "relationship": "supports"}
                        for alias in aliases
                    ],
                    "limitations": [],
                }
            ],
            "assessments": [
                {
                    "asset": asset,
                    "horizon": horizon,
                    "direction": "neutral",
                    "confidence": "medium",
                    "summary": "assessment",
                    "evidence": [
                        {"alias": "ev_001", "relevance": "high", "relationship": "supports"}
                    ],
                    "factors_missing": [],
                }
                for horizon in horizons
            ],
            "factor_checks": [
                {"factor": factor, "status": factor_status, "evidence": []} for factor in factors
            ],
            "missing_data": [],
            "warnings": [],
        }
    )


def make_router(
    clients=None,
    routes=None,
    *,
    settings=None,
    client_factory=None,
) -> Router:
    def factory(provider):
        # one client is reused for retries; several are consumed in call order
        return clients[0] if len(clients) == 1 else clients.pop(0)

    return Router(
        routes or make_routes({"forex_specialist": [("groq", "model-a")]}),
        settings or make_settings(groq_api_key="test-key"),
        client_factory=client_factory or factory,
        limiter=RateLimiter(InMemoryLimiterStore()),
        breaker=CircuitBreaker(),
        budget=RunBudget(max_calls=20, max_tokens=100_000),
        sleep=lambda seconds: None,
    )


@pytest.mark.parametrize("agent_class", SPECIALISTS)
async def test_specialist_returns_one_assessment_per_horizon(agent_class) -> None:
    routes = make_routes({agent_class.key: [("groq", "model-a")]})
    agent = agent_class(
        make_router([FakeChatClient([specialist_output(agent_class.assets[0])])], routes=routes)
    )

    result = await agent.run(context_for(agent_class.assets[0]), run_id=uuid4(), now=NOW)

    assert isinstance(result, SpecialistReport)
    assert {assessment.horizon for assessment in result.assessments} == {
        "short",
        "medium",
        "long",
    }


async def test_missing_horizon_triggers_one_regeneration() -> None:
    client = FakeChatClient(
        [
            specialist_output("EURUSD", horizons=("short", "medium")),
            specialist_output("EURUSD"),
        ]
    )
    agent = ForexSpecialist(make_router([client]))

    result = await agent.run(context_for("EURUSD"), run_id=uuid4(), now=NOW)

    assert isinstance(result, SpecialistReport)
    assert len(client.calls) == 2
    assert "No assessment for horizon 'long'" in client.calls[1]["messages"][1]["content"]


async def test_invented_alias_fails_after_one_regeneration() -> None:
    client = FakeChatClient(
        [
            specialist_output("EURUSD", aliases=("ev_999",)),
            specialist_output("EURUSD", aliases=("ev_999",)),
        ]
    )
    agent = ForexSpecialist(make_router([client]))

    result = await agent.run(context_for("EURUSD"), run_id=uuid4(), now=NOW)

    assert isinstance(result, AgentFailure)
    assert result.status == "insufficient_data"
    assert result.assets == ("EURUSD",)
    assert "unknown alias 'ev_999'" in client.calls[1]["messages"][1]["content"]


async def test_omitted_critical_factor_triggers_regeneration() -> None:
    client = FakeChatClient([specialist_output("EURUSD", factors=()), specialist_output("EURUSD")])
    agent = ForexSpecialist(make_router([client]))

    result = await agent.run(context_for("EURUSD"), run_id=uuid4(), now=NOW)

    assert isinstance(result, SpecialistReport)
    assert len(client.calls) == 2
    assert "not covered by factor_checks" in client.calls[1]["messages"][1]["content"]


async def test_critical_factor_reported_missing_is_kept() -> None:
    client = FakeChatClient([specialist_output("EURUSD", factor_status="missing")])
    agent = ForexSpecialist(make_router([client]))

    result = await agent.run(context_for("EURUSD"), run_id=uuid4(), now=NOW)

    assert isinstance(result, SpecialistReport)
    assert result.factor_checks[0].status == "missing"
    assert len(client.calls) == 1


async def test_failed_specialist_only_marks_its_own_asset() -> None:
    runs = []
    for agent_class, response in (
        (ForexSpecialist, specialist_output("EURUSD")),
        (GoldSpecialist, ProviderError("boom")),
        (CryptoSpecialist, specialist_output("BTCUSD")),
    ):
        routes = make_routes({agent_class.key: [("groq", "model-a")]})
        agent = agent_class(make_router([FakeChatClient([response])], routes=routes))
        runs.append(agent.run(context_for(agent_class.assets[0]), run_id=uuid4(), now=NOW))

    results = await asyncio.gather(*runs)

    failures = [result for result in results if isinstance(result, AgentFailure)]
    reports = [result for result in results if isinstance(result, SpecialistReport)]
    assert len(failures) == 1
    assert failures[0].assets == ("XAUUSD",)
    assert {report.agent_key for report in reports} == {"forex_specialist", "crypto_specialist"}


async def test_second_pass_verifier_uses_another_provider_and_can_force_regeneration() -> None:
    settings = make_settings(
        mistral_api_key="mistral-key",
        groq_api_key="groq-key",
        verifier_second_pass=True,
    )
    routes = make_routes(
        {
            "forex_specialist": [("mistral", "mistral-medium")],
            "verifier": [("mistral", "verifier-same"), ("groq", "verifier-other")],
        },
        providers={
            "mistral": ("https://mistral.test/v1", "MISTRAL_API_KEY"),
            "groq": ("https://groq.test/v1", "GROQ_API_KEY"),
        },
    )
    specialist_client = FakeChatClient([specialist_output("EURUSD"), specialist_output("EURUSD")])
    verifier_client = FakeChatClient(
        [
            json.dumps(
                {
                    "verdicts": [
                        {
                            "finding_id": "fx_001",
                            "verdict": "unsupported",
                            "reason": "the evidence does not show the rate",
                        }
                    ]
                }
            )
        ]
    )
    clients = {"mistral": specialist_client, "groq": verifier_client}
    agent = ForexSpecialist(
        make_router(
            routes=routes,
            settings=settings,
            client_factory=lambda provider: clients[provider.name],
        )
    )

    result = await agent.run(context_for("EURUSD"), run_id=uuid4(), now=NOW)

    assert isinstance(result, SpecialistReport)
    # the verifier never used the author's provider
    assert len(specialist_client.calls) == 2
    assert verifier_client.calls
    assert (
        "Second-pass verifier marked fx_001 unsupported"
        in specialist_client.calls[1]["messages"][1]["content"]
    )


def test_specialists_cover_all_twelve_assets() -> None:
    covered = {asset for agent_class in SPECIALISTS for asset in agent_class.assets}
    assert covered == {
        "XAUUSD",
        "XAGUSD",
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "AUDUSD",
        "USDCAD",
        "USDCHF",
        "NZDUSD",
        "BTCUSD",
        "ETHUSD",
        "SOLUSD",
    }


def test_specialists_and_contrarian_use_different_model_families(clean_env) -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://u:p@localhost/db",
        redis_url="redis://localhost:6379/0",
    )
    routes = load_model_routes(settings)

    specialist_families = {
        model_family(routes.agents[key][0].provider, routes.agents[key][0].model)
        for key in ("forex_specialist", "gold_specialist", "crypto_specialist")
    }
    contrarian = routes.agents["risk_contrarian"][0]

    assert model_family(contrarian.provider, contrarian.model) not in specialist_families
