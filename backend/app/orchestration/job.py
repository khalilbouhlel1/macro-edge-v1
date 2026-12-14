"""End-to-end execution of one analysis run: real clients, database and checkpointer."""

from __future__ import annotations

import logging
from uuid import UUID

import httpx2
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.context import EvidenceView
from app.agents.recorder import AgentRunRepository
from app.config import load_model_routes, load_settings
from app.db import create_engine, create_redis, create_session_factory
from app.evidence.ranking import EVIDENCE_PROMPT_LIMIT
from app.features.build import build_feature_evidence
from app.llm.breaker import CircuitBreaker
from app.llm.budget import RunBudget
from app.llm.client import OpenAICompatibleClient
from app.llm.limiter import RateLimiter, RedisLimiterStore
from app.llm.router import Router
from app.models import (
    AgentFinding,
    Asset,
    AssetFactor,
    DataSource,
    DebateMessage,
    DebateRound,
    EvidenceItem,
)
from app.orchestration.deps import GraphDeps, TrackingRecorder
from app.orchestration.persist import persist_assessments
from app.orchestration.runner import postgres_checkpointer, run_analysis
from app.orchestration.runs import fail_run, finish_run, mark_running

logger = logging.getLogger(__name__)


async def execute_run(run_id: UUID) -> dict:
    settings = load_settings()
    routes = load_model_routes(settings)
    keys = settings.provider_keys()
    engine = create_engine(settings.database_url)
    redis = create_redis(settings.redis_url)
    http_client = httpx2.AsyncClient(timeout=120)
    try:
        async with create_session_factory(engine)() as session:
            run = await mark_running(session, run_id)
            if run is None:
                return {"status": "missing"}

            reasons: list[str] = []
            router = Router(
                routes,
                settings,
                client_factory=lambda provider: OpenAICompatibleClient(
                    provider.base_url, keys[provider.key_env], client=http_client
                ),
                limiter=RateLimiter(RedisLimiterStore(redis)),
                breaker=CircuitBreaker(),
                budget=RunBudget(settings.run_call_budget, settings.run_token_budget),
            )
            factors, critical = await _factors_by_asset(session)
            deps = GraphDeps(
                router=router,
                settings=settings,
                evidence_loader=lambda: _load_evidence(session),
                feature_builder=lambda: build_feature_evidence(session),
                findings_persister=lambda findings: _persist_findings(session, run_id, findings),
                debate_persister=lambda round_number, challenges, responses: _persist_debate(
                    session, run_id, round_number, challenges, responses
                ),
                assessment_persister=lambda run_id_text, assessments, errors: persist_assessments(
                    session, UUID(run_id_text), assessments, errors
                ),
                recorder=TrackingRecorder(AgentRunRepository(session), reasons),
                factors_by_asset=factors,
                critical_by_asset=critical,
                degraded_reasons=reasons,
            )
            try:
                async with postgres_checkpointer(settings.database_url) as checkpointer:
                    state = await run_analysis(
                        run_id,
                        assets=list(run.assets),
                        horizons=list(run.horizons),
                        deps=deps,
                        checkpointer=checkpointer,
                    )
            except Exception as error:  # noqa: BLE001 - the run row must record any failure
                logger.exception("analysis run failed", extra={"run_id": str(run_id)})
                await fail_run(session, run_id, str(error))
                raise
            await finish_run(session, run_id, state)
            return {
                "status": state.get("status"),
                "degraded": state.get("degraded", False),
                "warnings": len(state.get("warnings", [])),
            }
    finally:
        await http_client.aclose()
        await redis.aclose()
        await engine.dispose()


async def _load_evidence(session: AsyncSession) -> list[EvidenceView]:
    rows = (
        await session.execute(
            select(EvidenceItem, DataSource.name)
            .join(DataSource, EvidenceItem.source_id == DataSource.id)
            .order_by(EvidenceItem.observed_at.desc())
            .limit(EVIDENCE_PROMPT_LIMIT * 3)
        )
    ).all()
    return [
        EvidenceView(
            alias="",
            statement=item.statement,
            source=source_name,
            observed_at=item.observed_at,
            quality=item.quality,
            evidence_type=item.evidence_type,
        )
        for item, source_name in rows
    ]


async def _factors_by_asset(
    session: AsyncSession,
) -> tuple[dict[str, tuple[str, ...]], dict[str, tuple[str, ...]]]:
    rows = (
        await session.execute(
            select(Asset.symbol, AssetFactor.factor_key, AssetFactor.critical).join(
                AssetFactor, AssetFactor.asset_id == Asset.id
            )
        )
    ).all()
    factors: dict[str, list[str]] = {}
    critical: dict[str, list[str]] = {}
    for symbol, factor_key, is_critical in rows:
        factors.setdefault(symbol, []).append(factor_key)
        if is_critical:
            critical.setdefault(symbol, []).append(factor_key)
    return (
        {symbol: tuple(values) for symbol, values in factors.items()},
        {symbol: tuple(values) for symbol, values in critical.items()},
    )


async def _persist_findings(
    session: AsyncSession, run_id: UUID, findings: list[dict]
) -> list[dict]:
    rows = []
    for finding in findings:
        row = AgentFinding(
            run_id=run_id,
            finding_key=finding["finding_id"],
            agent_key=finding["agent_key"],
            asset=finding.get("asset"),
            horizon=finding.get("horizon"),
            direction=finding["direction"],
            statement_type=finding["statement_type"],
            statement=finding["statement"],
            importance=finding["importance"],
            confidence=finding.get("confidence"),
            evidence_aliases=finding["evidence"],
            verification_status=finding["verification_status"],
            verifier_notes=finding["verifier_notes"],
        )
        session.add(row)
        rows.append(row)
    await session.flush()
    persisted = [
        {**finding, "db_id": str(row.id)} for finding, row in zip(findings, rows, strict=True)
    ]
    await session.commit()
    return persisted


async def _persist_debate(
    session: AsyncSession,
    run_id: UUID,
    round_number: int,
    challenges: list[dict],
    responses: list[dict],
) -> None:
    round_row = await session.scalar(
        select(DebateRound).where(
            DebateRound.run_id == run_id, DebateRound.round_number == round_number
        )
    )
    if round_row is None:
        round_row = DebateRound(run_id=run_id, round_number=round_number)
        session.add(round_row)
        await session.flush()
    finding_ids = dict(
        (
            await session.execute(
                select(AgentFinding.finding_key, AgentFinding.id).where(
                    AgentFinding.run_id == run_id
                )
            )
        ).all()
    )
    for challenge in challenges:
        session.add(
            DebateMessage(
                round_id=round_row.id,
                role="challenge",
                challenge_id=challenge["challenge_id"],
                target_finding_id=finding_ids.get(challenge["target_finding"]),
                asset=challenge["asset"],
                severity=challenge["severity"],
                claim=challenge["claim"],
                evidence_aliases=challenge["evidence"],
                required_action=challenge["required_action"],
                resolution_state="open",
            )
        )
    for response in responses:
        session.add(
            DebateMessage(
                round_id=round_row.id,
                role="response",
                challenge_id=response["challenge_id"],
                asset=response["asset"],
                outcome=response["outcome"],
                evidence_aliases=response["evidence"],
                resolution_state=response["resolution_state"],
                limitation=response.get("limitation"),
            )
        )
    await session.commit()
