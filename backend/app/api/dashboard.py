"""Dashboard aggregate view."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import (
    AnalysisRun,
    DataSource,
    EconomicEvent,
    EvidenceItem,
    MacroAssessment,
    NewsArticle,
)
from app.outcomes import hit_rate_by_confidence

router = APIRouter(tags=["dashboard"])


class DashboardRunOut(BaseModel):
    id: UUID
    status: str
    degraded: bool
    debate_round: int
    created_at: datetime


class DashboardAssessmentOut(BaseModel):
    asset: str
    horizon: str
    direction: str
    confidence: str
    summary: str
    created_at: datetime


class DashboardEventOut(BaseModel):
    event_name: str
    currency: str
    scheduled_at: datetime
    importance: str


class DashboardNewsOut(BaseModel):
    title: str
    url: str
    published_at: datetime | None


class DashboardWarningOut(BaseModel):
    source: str
    status: str
    reason: str | None


class DashboardOut(BaseModel):
    latest_run: DashboardRunOut | None
    assessments: list[DashboardAssessmentOut]
    events: list[DashboardEventOut]
    news: list[DashboardNewsOut]
    provider_warnings: list[DashboardWarningOut]
    stale_evidence: int


class HitRateOut(BaseModel):
    confidence: str
    total: int
    hits: int
    hit_rate: float


@router.get("/outcomes/hit-rate", response_model=list[HitRateOut])
async def get_hit_rate(session: AsyncSession = Depends(get_session)) -> list[HitRateOut]:
    """Directional hit rate per confidence level (descriptive, not calibrated)."""
    return [HitRateOut(**row) for row in await hit_rate_by_confidence(session)]


@router.get("/dashboard", response_model=DashboardOut)
async def get_dashboard(session: AsyncSession = Depends(get_session)) -> DashboardOut:
    latest_run = await session.scalar(
        select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(1)
    )
    assessment_rows = (
        await session.scalars(
            select(MacroAssessment).order_by(MacroAssessment.created_at.desc()).limit(60)
        )
    ).all()
    latest: dict[tuple[str, str], MacroAssessment] = {}
    for row in assessment_rows:
        latest.setdefault((row.asset, row.horizon), row)
    events = (
        await session.scalars(
            select(EconomicEvent).order_by(EconomicEvent.scheduled_at.desc()).limit(10)
        )
    ).all()
    news = (
        await session.scalars(
            select(NewsArticle).order_by(NewsArticle.published_at.desc().nullslast()).limit(10)
        )
    ).all()
    warnings = (
        await session.scalars(
            select(DataSource)
            .where(DataSource.status.in_(("error", "disabled")))
            .order_by(DataSource.name)
            .limit(20)
        )
    ).all()
    stale_evidence = (
        await session.execute(
            select(func.count()).select_from(EvidenceItem).where(EvidenceItem.quality != "valid")
        )
    ).scalar_one()

    return DashboardOut(
        latest_run=(
            DashboardRunOut(
                id=latest_run.id,
                status=latest_run.status,
                degraded=latest_run.degraded,
                debate_round=latest_run.debate_round,
                created_at=latest_run.created_at,
            )
            if latest_run
            else None
        ),
        assessments=[
            DashboardAssessmentOut(
                asset=row.asset,
                horizon=row.horizon,
                direction=row.direction,
                confidence=row.confidence,
                summary=row.summary,
                created_at=row.created_at,
            )
            for row in latest.values()
        ],
        events=[
            DashboardEventOut(
                event_name=row.event_name,
                currency=row.currency,
                scheduled_at=row.scheduled_at,
                importance=row.importance,
            )
            for row in events
        ],
        news=[
            DashboardNewsOut(title=row.title, url=row.url, published_at=row.published_at)
            for row in news
        ],
        provider_warnings=[
            DashboardWarningOut(source=row.name, status=row.status, reason=row.status_reason)
            for row in warnings
        ],
        stale_evidence=stale_evidence,
    )
