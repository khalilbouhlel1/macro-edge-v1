"""Analysis endpoints: start a run and read its status."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db import get_session
from app.errors import ApiError
from app.models import AgentFinding, AgentRun, DebateMessage, DebateRound
from app.orchestration.runs import DuplicateRun, create_run, get_run

router = APIRouter(prefix="/analysis", tags=["analysis"])


class RunRequest(BaseModel):
    assets: list[str] = Field(min_length=1)
    horizons: list[str] = Field(min_length=1)
    trigger_type: str = "manual"


class RunAccepted(BaseModel):
    analysis_id: UUID
    status: str


class FailedAgentOut(BaseModel):
    agent_key: str
    error: str | None


class RunDetail(BaseModel):
    id: UUID
    status: str
    trigger_type: str
    assets: list[str]
    horizons: list[str]
    degraded: bool
    degraded_reasons: list[str]
    warnings: list[str]
    debate_round: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    completed_agents: list[str]
    failed_agents: list[FailedAgentOut]
    findings_count: int


class AgentRunOut(BaseModel):
    id: UUID
    agent_key: str
    provider: str | None
    model: str | None
    route_index: int | None
    fallback_reason: str | None
    prompt_version: str
    probe_mode: str | None
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int | None
    status: str
    error: str | None
    created_at: datetime


class DebateMessageOut(BaseModel):
    id: UUID
    role: str
    challenge_id: str
    asset: str
    severity: str | None
    claim: str | None
    evidence: list
    required_action: str | None
    outcome: str | None
    resolution_state: str
    limitation: str | None
    created_at: datetime


class DebateRoundOut(BaseModel):
    round_number: int
    created_at: datetime
    messages: list[DebateMessageOut]


def _settings(request: Request) -> Settings:
    return request.app.state.settings


@router.post("/run", status_code=202, response_model=RunAccepted)
async def start_analysis(
    payload: RunRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> RunAccepted:
    settings = _settings(request)
    supported = [item.strip() for item in settings.supported_assets.split(",") if item.strip()]
    unknown = [asset for asset in payload.assets if asset not in supported]
    if unknown:
        raise ApiError(
            422,
            "UNSUPPORTED_ASSET",
            f"Unsupported assets: {', '.join(unknown)}. Supported: {', '.join(supported)}",
        )
    allowed_horizons = [
        item.strip() for item in settings.default_horizons.split(",") if item.strip()
    ]
    invalid = [horizon for horizon in payload.horizons if horizon not in allowed_horizons]
    if invalid:
        raise ApiError(
            422,
            "UNSUPPORTED_HORIZON",
            f"Unsupported horizons: {', '.join(invalid)}. Supported: {', '.join(allowed_horizons)}",
        )
    try:
        run = await create_run(
            session,
            assets=payload.assets,
            horizons=payload.horizons,
            trigger_type=payload.trigger_type,
        )
    except DuplicateRun as error:
        raise ApiError(409, "RUN_ALREADY_ACTIVE", str(error)) from error
    request.app.state.enqueue_analysis(str(run.id))
    return RunAccepted(analysis_id=run.id, status=run.status)


@router.get("/{run_id}", response_model=RunDetail)
async def get_analysis(run_id: UUID, session: AsyncSession = Depends(get_session)) -> RunDetail:
    run = await get_run(session, run_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", f"No analysis run with id {run_id}")
    agent_rows = (await session.scalars(select(AgentRun).where(AgentRun.run_id == run_id))).all()
    findings_count = (
        await session.execute(
            select(func.count()).select_from(AgentFinding).where(AgentFinding.run_id == run_id)
        )
    ).scalar_one()
    return RunDetail(
        id=run.id,
        status=run.status,
        trigger_type=run.trigger_type,
        assets=list(run.assets),
        horizons=list(run.horizons),
        degraded=run.degraded,
        degraded_reasons=list(run.degraded_reasons),
        warnings=list(run.warnings),
        debate_round=run.debate_round,
        error=run.error,
        created_at=run.created_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        completed_agents=sorted({row.agent_key for row in agent_rows if row.status == "ok"}),
        failed_agents=[
            FailedAgentOut(agent_key=row.agent_key, error=row.error)
            for row in agent_rows
            if row.status != "ok"
        ],
        findings_count=findings_count,
    )


@router.get("/{run_id}/agents", response_model=list[AgentRunOut])
async def get_run_agents(
    run_id: UUID, session: AsyncSession = Depends(get_session)
) -> list[AgentRunOut]:
    if await get_run(session, run_id) is None:
        raise ApiError(404, "RUN_NOT_FOUND", f"No analysis run with id {run_id}")
    rows = (
        await session.scalars(
            select(AgentRun).where(AgentRun.run_id == run_id).order_by(AgentRun.created_at)
        )
    ).all()
    return [
        AgentRunOut(
            id=row.id,
            agent_key=row.agent_key,
            provider=row.provider,
            model=row.model,
            route_index=row.route_index,
            fallback_reason=row.fallback_reason,
            prompt_version=row.prompt_version,
            probe_mode=row.probe_mode,
            prompt_tokens=row.prompt_tokens,
            completion_tokens=row.completion_tokens,
            latency_ms=row.latency_ms,
            status=row.status,
            error=row.error,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/{run_id}/debate", response_model=list[DebateRoundOut])
async def get_run_debate(
    run_id: UUID, session: AsyncSession = Depends(get_session)
) -> list[DebateRoundOut]:
    if await get_run(session, run_id) is None:
        raise ApiError(404, "RUN_NOT_FOUND", f"No analysis run with id {run_id}")
    rounds = (
        await session.scalars(
            select(DebateRound)
            .where(DebateRound.run_id == run_id)
            .order_by(DebateRound.round_number)
        )
    ).all()
    messages = (
        await session.scalars(
            select(DebateMessage)
            .join(DebateRound, DebateMessage.round_id == DebateRound.id)
            .where(DebateRound.run_id == run_id)
            .order_by(DebateMessage.created_at)
        )
    ).all()
    by_round: dict = {}
    for message in messages:
        by_round.setdefault(message.round_id, []).append(message)
    return [
        DebateRoundOut(
            round_number=debate_round.round_number,
            created_at=debate_round.created_at,
            messages=[
                DebateMessageOut(
                    id=message.id,
                    role=message.role,
                    challenge_id=message.challenge_id,
                    asset=message.asset,
                    severity=message.severity,
                    claim=message.claim,
                    evidence=list(message.evidence_aliases),
                    required_action=message.required_action,
                    outcome=message.outcome,
                    resolution_state=message.resolution_state,
                    limitation=message.limitation,
                    created_at=message.created_at,
                )
                for message in by_round.get(debate_round.id, [])
            ],
        )
        for debate_round in rounds
    ]
