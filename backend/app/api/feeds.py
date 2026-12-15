"""News and economic calendar feeds."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import EconomicEvent, NewsArticle

router = APIRouter(tags=["feeds"])


class NewsOut(BaseModel):
    id: object
    title: str
    url: str
    summary: str | None
    published_at: datetime | None
    observed_at: datetime | None
    validation_status: str


class CalendarEventOut(BaseModel):
    id: object
    event_name: str
    currency: str
    scheduled_at: datetime
    importance: str
    actual: float | None
    forecast: float | None
    previous: float | None
    unit: str | None


@router.get("/news", response_model=list[NewsOut])
async def list_news(
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[NewsOut]:
    statement = select(NewsArticle).order_by(NewsArticle.published_at.desc().nullslast())
    if from_ is not None:
        statement = statement.where(NewsArticle.published_at >= from_)
    if to is not None:
        statement = statement.where(NewsArticle.published_at <= to)
    rows = (await session.scalars(statement.limit(limit))).all()
    return [
        NewsOut(
            id=row.id,
            title=row.title,
            url=row.url,
            summary=row.summary,
            published_at=row.published_at,
            observed_at=row.observed_at,
            validation_status=row.validation_status,
        )
        for row in rows
    ]


@router.get("/calendar", response_model=list[CalendarEventOut])
async def list_calendar(
    currency: str | None = None,
    importance: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
) -> list[CalendarEventOut]:
    statement = select(EconomicEvent).order_by(EconomicEvent.scheduled_at.desc())
    if currency:
        statement = statement.where(EconomicEvent.currency == currency.upper())
    if importance:
        statement = statement.where(EconomicEvent.importance == importance)
    if from_ is not None:
        statement = statement.where(EconomicEvent.scheduled_at >= from_)
    if to is not None:
        statement = statement.where(EconomicEvent.scheduled_at <= to)
    rows = (await session.scalars(statement.limit(limit))).all()
    return [
        CalendarEventOut(
            id=row.id,
            event_name=row.event_name,
            currency=row.currency,
            scheduled_at=row.scheduled_at,
            importance=row.importance,
            actual=float(row.actual) if row.actual is not None else None,
            forecast=float(row.forecast) if row.forecast is not None else None,
            previous=float(row.previous) if row.previous is not None else None,
            unit=row.unit,
        )
        for row in rows
    ]
