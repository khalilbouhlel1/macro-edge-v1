"""Asset assessment endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import MacroAssessment, MarketScenario

router = APIRouter(prefix="/assets", tags=["assets"])


class ScenarioOut(BaseModel):
    scenario_type: str
    confidence: str
    conditions: str
    confirmation: str
    invalidation: str
    evidence: list[str]


class AssessmentOut(BaseModel):
    id: UUID
    run_id: UUID
    asset: str
    horizon: str
    direction: str
    confidence: str
    summary: str
    supporting_evidence: list[str]
    contradictory_evidence: list[str]
    unresolved_disagreements: list[str]
    validation_errors: list
    supersedes_id: UUID | None
    created_at: datetime
    scenarios: list[ScenarioOut]


class AssessmentHistoryOut(BaseModel):
    id: UUID
    run_id: UUID
    asset: str
    horizon: str
    direction: str
    confidence: str
    summary: str
    supersedes_id: UUID | None
    created_at: datetime


class AssetOut(BaseModel):
    symbol: str
    name: str
    asset_class: str
    enabled: bool


@router.get("", response_model=list[AssetOut])
async def list_assets(session: AsyncSession = Depends(get_session)) -> list[AssetOut]:
    from app.models import Asset

    rows = (await session.scalars(select(Asset).order_by(Asset.symbol))).all()
    return [
        AssetOut(symbol=row.symbol, name=row.name, asset_class=row.asset_class, enabled=row.enabled)
        for row in rows
    ]


async def _scenarios_for(
    session: AsyncSession, assessment_ids: list[UUID]
) -> dict[UUID, list[ScenarioOut]]:
    if not assessment_ids:
        return {}
    rows = (
        await session.scalars(
            select(MarketScenario).where(MarketScenario.assessment_id.in_(assessment_ids))
        )
    ).all()
    grouped: dict[UUID, list[ScenarioOut]] = {}
    for row in rows:
        grouped.setdefault(row.assessment_id, []).append(
            ScenarioOut(
                scenario_type=row.scenario_type,
                confidence=row.confidence,
                conditions=row.conditions,
                confirmation=row.confirmation,
                invalidation=row.invalidation,
                evidence=list(row.evidence_aliases),
            )
        )
    return grouped


@router.get("/{symbol}/analysis", response_model=list[AssessmentOut])
async def get_asset_analysis(
    symbol: str, session: AsyncSession = Depends(get_session)
) -> list[AssessmentOut]:
    """The latest assessment per horizon for one asset."""
    rows = (
        await session.scalars(
            select(MacroAssessment)
            .where(MacroAssessment.asset == symbol.upper())
            .order_by(MacroAssessment.created_at.desc())
        )
    ).all()
    latest: dict[str, MacroAssessment] = {}
    for row in rows:
        latest.setdefault(row.horizon, row)
    selected = list(latest.values())
    scenarios = await _scenarios_for(session, [row.id for row in selected])
    return [
        AssessmentOut(
            id=row.id,
            run_id=row.run_id,
            asset=row.asset,
            horizon=row.horizon,
            direction=row.direction,
            confidence=row.confidence,
            summary=row.summary,
            supporting_evidence=list(row.supporting_evidence),
            contradictory_evidence=list(row.contradictory_evidence),
            unresolved_disagreements=list(row.unresolved_disagreements),
            validation_errors=list(row.validation_errors),
            supersedes_id=row.supersedes_id,
            created_at=row.created_at,
            scenarios=scenarios.get(row.id, []),
        )
        for row in selected
    ]


@router.get("/{symbol}/history", response_model=list[AssessmentHistoryOut])
async def get_asset_history(
    symbol: str, session: AsyncSession = Depends(get_session)
) -> list[AssessmentHistoryOut]:
    rows = (
        await session.scalars(
            select(MacroAssessment)
            .where(MacroAssessment.asset == symbol.upper())
            .order_by(MacroAssessment.created_at.desc())
        )
    ).all()
    return [
        AssessmentHistoryOut(
            id=row.id,
            run_id=row.run_id,
            asset=row.asset,
            horizon=row.horizon,
            direction=row.direction,
            confidence=row.confidence,
            summary=row.summary,
            supersedes_id=row.supersedes_id,
            created_at=row.created_at,
        )
        for row in rows
    ]
