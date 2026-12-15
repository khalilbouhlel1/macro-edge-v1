"""The full graph on a fake client, plus node unit tests."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.agents.context import EvidenceView
from app.agents.specialists import SPECIALISTS
from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.client import Completion
from app.llm.limiter import LimitDecision
from app.llm.router import Router
from app.orchestration.deps import GraphDeps, TrackingRecorder
from app.orchestration.nodes import debate_router, features, validate
from app.orchestration.runner import run_analysis
from tests.fakes import make_routes, make_settings

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
ASSETS = ("XAUUSD", "EURUSD", "BTCUSD")
HORIZONS = ("short", "medium", "long")
ASSET_TO_SPECIALIST = {asset: agent.key for agent in SPECIALISTS for asset in agent.assets}
FACTORS = {
    "EURUSD": ("rate_differential",),
    "XAUUSD": ("real_yields",),
    "BTCUSD": ("liquidity",),
    "XAGUSD": ("real_yields",),
    "GBPUSD": ("rate_differential",),
    "USDJPY": ("rate_differential",),
    "AUDUSD": ("rate_differential",),
    "USDCAD": ("rate_differential",),
    "USDCHF": ("snb_policy",),
    "NZDUSD": ("rate_differential",),
    "ETHUSD": ("liquidity",),
    "SOLUSD": ("liquidity",),
}
ALL_ASSETS = tuple(FACTORS)


def make_router(client, routes=None, *, limiter=None) -> Router:
    return Router(
        routes or graph_routes(),
        make_settings(groq_api_key="test-key"),
        client_factory=lambda provider: client,
        limiter=limiter or AllowAllLimiter(),
        breaker=CircuitBreaker(),
        budget=RunBudget(max_calls=500, max_tokens=10_000_000),
        sleep=lambda seconds: None,
    )


class AllowAllLimiter:
    async def acquire(self, **kwargs) -> LimitDecision:
        return LimitDecision(True)


class DenyFirstLimiter:
    def __init__(self) -> None:
        self.denied = False

    async def acquire(self, **kwargs) -> LimitDecision:
        if not self.denied:
            self.denied = True
            return LimitDecision(False, reason="denied: requests per minute")
        return LimitDecision(True)


def graph_routes(duplicate: bool = False):
    routes = {
        "news_intelligence": [("groq", "shared")],
        "economic_data": [("groq", "shared")],
        "central_bank": [("groq", "shared")],
        "market_conditions": [("groq", "shared")],
        "forex_specialist": [("groq", "specialist")],
        "gold_specialist": [("groq", "specialist")],
        "crypto_specialist": [("groq", "specialist")],
        "risk_contrarian": [("groq", "contrarian")],
        "chief_strategist": [("groq", "strategist")],
        "verifier": [("groq", "verifier")],
    }
    if duplicate:
        routes = {
            agent: [*entries, (entries[0][0], f"{entries[0][1]}-backup")]
            for agent, entries in routes.items()
        }
    return make_routes(routes)


def shared_json() -> str:
    return json.dumps(
        {
            "data_freshness": "fresh",
            "summary": "shared view",
            "findings": [],
            "factor_checks": [],
            "missing_data": [],
            "warnings": [],
        }
    )


def specialist_json(asset: str) -> str:
    return json.dumps(
        {
            "data_freshness": "fresh",
            "summary": f"{asset} view",
            "findings": [
                {
                    "finding_id": "f_001",
                    "asset": asset,
                    "direction": "neutral",
                    "statement_type": "fact",
                    "statement": f"{asset} is at 1.0842.",
                    "importance": "high",
                    "confidence": "medium",
                    "evidence": [
                        {"alias": "ev_001", "relevance": "high", "relationship": "supports"}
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
                for horizon in HORIZONS
            ],
            "factor_checks": [
                {"factor": factor, "status": "neutral", "evidence": []} for factor in FACTORS[asset]
            ],
            "missing_data": [],
            "warnings": [],
        }
    )


def contrarian_json(asset: str) -> str:
    return json.dumps(
        {
            "challenges": [
                {
                    "challenge_id": f"ch_{asset}",
                    "asset": asset,
                    "target_finding": f"{ASSET_TO_SPECIALIST[asset]}:f_001",
                    "severity": "high",
                    "claim": f"The {asset} assessment is not supported strongly enough.",
                    "evidence": ["ev_001"],
                    "required_action": "Cite stronger evidence or revise the assessment.",
                }
            ]
        }
    )


def responses_json(challenge_ids: list[str], *, resolve: bool) -> str:
    return json.dumps(
        {
            "responses": [
                {
                    "challenge_id": challenge_id,
                    "outcome": "rebutted_with_evidence" if resolve else "data_missing",
                    "evidence": ["ev_001"] if resolve else [],
                    "limitation": None,
                    "revised_finding": None,
                }
                for challenge_id in challenge_ids
            ]
        }
    )


def strategist_json(assets=ASSETS) -> str:
    return json.dumps(
        {
            "summary": "synthesis",
            "assessments": [
                {
                    "asset": asset,
                    "horizon": horizon,
                    "direction": "neutral",
                    "confidence": "medium",
                    "summary": "balanced view",
                    "supporting_evidence": ["ev_001"],
                    "contradictory_evidence": [],
                    "unresolved_disagreements": [],
                    "factor_checks": [
                        {"factor": factor, "status": "neutral", "evidence": []}
                        for factor in FACTORS[asset]
                    ],
                    "scenarios": [
                        {
                            "scenario_type": scenario_type,
                            "confidence": "medium",
                            "conditions": f"{scenario_type} conditions",
                            "confirmation": "confirmation",
                            "invalidation": "invalidation",
                            "evidence": [
                                {
                                    "alias": "ev_001",
                                    "relevance": "medium",
                                    "relationship": "supports",
                                }
                            ],
                        }
                        for scenario_type in ("bullish", "bearish", "neutral")
                    ],
                }
                for asset in assets
                for horizon in HORIZONS
            ],
        }
    )


def asset_of(text: str) -> str:
    match = re.search(r"Assets: (\w+)", text)
    return match.group(1) if match else "EURUSD"


class GraphClient:
    def __init__(self, *, resolve: bool = True) -> None:
        self.resolve = resolve
        self.calls: list[dict] = []

    async def complete(self, *, model, messages, temperature, response_format=None) -> Completion:
        self.calls.append({"model": model, "messages": messages})
        text = messages[-1]["content"]
        role = model.split("-")[0]
        if role == "shared":
            payload = shared_json()
        elif role == "contrarian":
            payload = contrarian_json(asset_of(text))
        elif role == "specialist":
            if "Respond to every challenge" in text:
                ids = re.findall(r'<challenge id="([^"]+)"', text)
                payload = responses_json(ids, resolve=self.resolve)
            else:
                payload = specialist_json(asset_of(text))
        elif role == "strategist":
            match = re.search(r"Assets: ([^\n]+)", text)
            assets = (
                tuple(item.strip() for item in match.group(1).split(",") if item.strip())
                if match
                else ASSETS
            )
            payload = strategist_json(assets)
        else:
            payload = "{}"
        return Completion(text=payload, prompt_tokens=10, completion_tokens=5, latency_ms=1)


class KilledClient(GraphClient):
    """Fails once on the contrarian call, like a process killed mid-run."""

    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    async def complete(self, *, model, messages, temperature, response_format=None) -> Completion:
        if model.startswith("contrarian") and not self.failed:
            self.failed = True
            raise RuntimeError("worker killed")
        return await super().complete(
            model=model, messages=messages, temperature=temperature, response_format=response_format
        )


def evidence_loader():
    view = EvidenceView(
        alias="",
        statement="EURUSD reference rate 1.0842",
        source="test_source",
        observed_at=NOW,
        quality="valid",
        evidence_type="economic_observation",
    )

    async def load() -> list[EvidenceView]:
        return [view]

    return load


async def no_features() -> int:
    return 0


def make_deps(
    router: Router, *, loader=None, features_builder=None, persisted: list | None = None
) -> GraphDeps:
    reasons: list[str] = []
    records: list = persisted if persisted is not None else []

    async def persist(run_id: str, assessments: list[dict], errors: list[dict]) -> list[str]:
        records.append({"run_id": run_id, "assessments": assessments, "errors": errors})
        return [f"assessment-{index}" for index in range(len(assessments))]

    return GraphDeps(
        router=router,
        settings=router.settings,
        evidence_loader=loader or evidence_loader(),
        feature_builder=features_builder or no_features,
        recorder=TrackingRecorder(reasons=reasons),
        assessment_persister=persist,
        factors_by_asset=FACTORS,
        critical_by_asset=FACTORS,
        degraded_reasons=reasons,
    )


async def run_graph(
    deps: GraphDeps, saver: InMemorySaver, run_id, *, resume: bool = False, assets=ASSETS
):
    return await run_analysis(
        run_id,
        assets=list(assets),
        horizons=list(HORIZONS),
        deps=deps,
        checkpointer=saver,
        resume=resume,
    )


async def test_full_graph_passes_on_the_fake_client() -> None:
    client = GraphClient(resolve=True)
    persisted: list = []
    state = await run_graph(
        make_deps(make_router(client), persisted=persisted), InMemorySaver(), uuid4()
    )

    assert state["status"] == "completed"
    assert state["debate_round"] == 1
    assert {challenge["asset"] for challenge in state["challenges"]} == set(ASSETS)
    assert state["unresolved_disagreements"] == []
    assert len(state["specialist_reports"]) == 3
    assert len(state["findings"]) == 3
    assert all(finding["verification_status"] == "verified" for finding in state["findings"])
    assert state["degraded"] is False
    assert len(state["assessment_ids"]) == 9
    assert persisted[0]["errors"] == []
    assert len(persisted[0]["assessments"]) == 9


async def test_full_graph_covers_all_twelve_assets() -> None:
    persisted: list = []
    state = await run_graph(
        make_deps(make_router(GraphClient()), persisted=persisted),
        InMemorySaver(),
        uuid4(),
        assets=ALL_ASSETS,
    )

    assert state["status"] == "completed", state.get("validation_errors")
    assert {finding["asset"] for finding in state["findings"]} == set(ALL_ASSETS)
    assert len(state["assessment_ids"]) == 12 * 3
    assert len(persisted[0]["assessments"]) == 12 * 3


async def test_second_validation_failure_stores_insufficient_data() -> None:
    client = GraphClient(resolve=False)
    persisted: list = []
    state = await run_graph(
        make_deps(make_router(client), persisted=persisted), InMemorySaver(), uuid4()
    )

    assert state["status"] == "completed_with_warnings"
    stored = persisted[0]
    assert stored["errors"]
    assert len(stored["assessments"]) == 9
    assert all(item["direction"] == "insufficient_data" for item in stored["assessments"])


async def test_debate_stops_after_two_rounds_and_keeps_unresolved() -> None:
    client = GraphClient(resolve=False)
    state = await run_graph(make_deps(make_router(client)), InMemorySaver(), uuid4())

    assert state["debate_round"] == 2
    unresolved_ids = {item["challenge_id"] for item in state["unresolved_disagreements"]}
    assert len(unresolved_ids) == 6  # 3 assets x 2 rounds
    assert any(item.startswith("r1_") for item in unresolved_ids)
    assert any(item.startswith("r2_") for item in unresolved_ids)


async def test_degraded_when_a_route_falls_back() -> None:
    routes = graph_routes(duplicate=True)
    router = make_router(GraphClient(), routes, limiter=DenyFirstLimiter())
    state = await run_graph(make_deps(router), InMemorySaver(), uuid4())

    assert state["degraded"] is True
    assert any("requests per minute" in reason for reason in state["degraded_reasons"])


async def test_killed_run_resumes_from_checkpoint() -> None:
    run_id = uuid4()
    saver = InMemorySaver()

    with pytest.raises(RuntimeError, match="worker killed"):
        await run_graph(make_deps(make_router(KilledClient())), saver, run_id)

    state = await run_graph(make_deps(make_router(GraphClient())), saver, run_id, resume=True)

    assert state["status"] == "completed"
    assert len(state["findings"]) == 3
    assert state["debate_round"] == 1


async def test_validate_node_ranks_caps_and_aliases() -> None:
    views = [
        EvidenceView(
            alias="",
            statement=f"item {index}",
            source="test",
            observed_at=NOW,
            quality="stale",
            evidence_type="news",
        )
        for index in range(25)
    ]
    state = {
        "warnings": [],
        "evidence": [
            {
                "alias": "",
                "statement": view.statement,
                "source": view.source,
                "observed_at": view.observed_at.isoformat(),
                "quality": view.quality,
                "evidence_type": view.evidence_type,
            }
            for view in views
        ],
    }
    update = await validate(state, make_deps(make_router(GraphClient())))

    assert len(update["evidence"]) == 20
    assert update["evidence"][0]["alias"] == "ev_001"
    assert update["aliases"]["ev_001"]
    assert any("Non-valid evidence" in warning for warning in update["warnings"])


async def test_features_node_reloads_and_realiases() -> None:
    calls = {"built": 0}

    async def build_features() -> int:
        calls["built"] += 1
        return 1

    async def loader() -> list[EvidenceView]:
        extra = (
            [
                EvidenceView(
                    alias="",
                    statement="computed feature",
                    source="test",
                    observed_at=NOW,
                    quality="valid",
                    evidence_type="feature",
                )
            ]
            if calls["built"]
            else []
        )
        return [
            EvidenceView(
                alias="",
                statement="raw item",
                source="test",
                observed_at=NOW,
                quality="valid",
                evidence_type="news",
            ),
            *extra,
        ]

    deps = make_deps(make_router(GraphClient()), loader=loader, features_builder=build_features)
    update = await features({"warnings": []}, deps)

    assert calls["built"] == 1
    # features rank ahead of news, and both were re-aliased
    assert [item["statement"] for item in update["evidence"]] == ["computed feature", "raw item"]
    assert set(update["aliases"]) == {"ev_001", "ev_002"}


async def test_debate_router_loops_only_while_rounds_remain() -> None:
    deps = make_deps(make_router(GraphClient()))
    challenge = {"challenge_id": "r1_ch_1", "severity": "high"}
    state = {
        "debate_round": 1,
        "round_challenges": [challenge],
        "responses": [],
        "unresolved_disagreements": [],
    }
    assert debate_router(state, deps)["router_next"] == "contrarian"

    state["debate_round"] = 2
    decision = debate_router(state, deps)
    assert decision["router_next"] == "end"
    assert decision["unresolved_disagreements"] == [challenge]
