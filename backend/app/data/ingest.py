"""Ingestion pipeline: fetch -> normalize -> validate -> dedupe -> store.

Rejected records never touch the database. Duplicates are skipped on
``(source_id, content_hash)``. Provider failures mark the source DATA_UNAVAILABLE
and store the reason on the source row so the status is visible.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import httpx2
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.providers.base import InvalidRecord, Provider, ProviderUnavailable
from app.data.quality import SeriesMeta, ValidationStatus, content_hash, validate_record
from app.data.rate_limit import RateLimiter
from app.data.records import Record
from app.models import (
    DataSource,
    EconomicEvent,
    EconomicObservation,
    MarketObservation,
    NewsArticle,
    RawDataEvent,
)

logger = logging.getLogger(__name__)

DATA_UNAVAILABLE = "DATA_UNAVAILABLE"


@dataclass(frozen=True)
class SeriesEntry:
    id: UUID
    meta: SeriesMeta


@dataclass
class IngestResult:
    source: str
    status: str
    fetched: int = 0
    stored: int = 0
    duplicates: int = 0
    rejected: int = 0
    labeled: dict[str, int] = field(default_factory=dict)
    reason: str | None = None

    @property
    def available(self) -> bool:
        return self.status != DATA_UNAVAILABLE


def _base_event_values(source_id: UUID, record: Record, digest: str, status: str, now: datetime):
    return {
        "source_id": source_id,
        "external_id": record.external_id,
        "content_hash": digest,
        "published_at": getattr(record, "published_at", None),
        "observed_at": getattr(record, "observed_at", None)
        or getattr(record, "period_at", None)
        or getattr(record, "scheduled_at", None),
        "retrieved_at": now,
        "source_url": getattr(record, "url", None) or getattr(record, "source_url", None),
        "payload": record.payload,
        "validation_status": status,
    }


async def _insert_raw_event(
    session: AsyncSession,
    source_id: UUID,
    record: Record,
    digest: str,
    status: str,
    now: datetime,
) -> UUID | None:
    statement = (
        pg_insert(RawDataEvent)
        .values(**_base_event_values(source_id, record, digest, status, now))
        .on_conflict_do_nothing(index_elements=["source_id", "content_hash"])
        .returning(RawDataEvent.id)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _previous_value(
    session: AsyncSession, series_id: UUID, period_at: datetime
) -> Decimal | None:
    statement = (
        select(EconomicObservation.value)
        .where(
            EconomicObservation.series_id == series_id,
            EconomicObservation.period_at < period_at,
        )
        .order_by(EconomicObservation.period_at.desc())
        .limit(1)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _previous_market_price(
    session: AsyncSession, series_id: UUID, observed_at: datetime
) -> Decimal | None:
    statement = (
        select(MarketObservation.price)
        .where(
            MarketObservation.series_id == series_id,
            MarketObservation.observed_at < observed_at,
        )
        .order_by(MarketObservation.observed_at.desc())
        .limit(1)
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def _store_projection(
    session: AsyncSession,
    record: Record,
    *,
    source_id: UUID,
    raw_event_id: UUID,
    digest: str,
    status: str,
    now: datetime,
    series: SeriesEntry | None,
) -> None:
    if record.kind == "news":
        statement = pg_insert(NewsArticle).values(
            source_id=source_id,
            raw_event_id=raw_event_id,
            title=record.title,
            url=record.url,
            summary=record.summary,
            published_at=record.published_at,
            observed_at=record.observed_at,
            retrieved_at=now,
            content_hash=digest,
            validation_status=status,
        )
        key = "content_hash"
    elif record.kind == "economic_event":
        statement = pg_insert(EconomicEvent).values(
            source_id=source_id,
            raw_event_id=raw_event_id,
            event_name=record.event_name,
            currency=record.currency or "unknown",
            scheduled_at=record.scheduled_at,
            importance=record.importance,
            actual=record.actual,
            forecast=record.forecast,
            previous=record.previous,
            revised_previous=record.revised_previous,
            unit=record.unit,
            source_url=record.source_url,
            published_at=record.published_at,
            observed_at=record.observed_at,
            retrieved_at=now,
            vintage=record.vintage,
            content_hash=digest,
            validation_status=status,
        )
        key = "content_hash"
    elif record.kind == "economic_observation":
        if record.value is None:
            return
        statement = pg_insert(EconomicObservation).values(
            source_id=source_id,
            raw_event_id=raw_event_id,
            series_id=series.id if series else None,
            period_at=record.period_at,
            published_at=record.published_at,
            retrieved_at=now,
            value=record.value,
            unit=record.unit or (series.meta.unit if series else "unknown"),
            currency=record.currency or (series.meta.currency if series else None),
            vintage=record.vintage,
            content_hash=digest,
            validation_status=status,
        )
        key = "content_hash"
    else:
        if record.price is None:
            return
        statement = pg_insert(MarketObservation).values(
            source_id=source_id,
            raw_event_id=raw_event_id,
            series_id=series.id if series else None,
            symbol=record.symbol,
            observed_at=record.observed_at,
            retrieved_at=now,
            price=record.price,
            volume=record.volume,
            unit=record.unit,
            currency=record.currency,
            vintage=record.vintage,
            content_hash=digest,
            validation_status=status,
        )
        key = "content_hash"
    await session.execute(
        statement.on_conflict_do_nothing(index_elements=["source_id", key])
    )


def _mark_source(
    source: DataSource, status: str, reason: str | None, now: datetime
) -> None:
    source.status = status
    source.status_reason = reason
    source.last_checked_at = now


async def ingest_source(
    provider: Provider,
    session: AsyncSession,
    source: DataSource,
    catalog: Mapping[str, SeriesEntry],
    limiter: RateLimiter,
    *,
    now: datetime | None = None,
) -> IngestResult:
    now = now or datetime.now(UTC)
    result = IngestResult(source=provider.name, status="ok")

    if not source.enabled:
        _mark_source(source, "disabled", "source disabled in data_sources", now)
        await session.commit()
        result.status = DATA_UNAVAILABLE
        result.reason = "source disabled"
        return result

    await limiter.acquire()
    try:
        raw_items = await provider.fetch()
    except (ProviderUnavailable, httpx2.HTTPError) as error:
        reason = str(error) or error.__class__.__name__
        status = "disabled" if getattr(error, "disabled", False) else "error"
        _mark_source(source, status, reason, now)
        await session.commit()
        logger.warning("provider unavailable", extra={"source": provider.name, "reason": reason})
        result.status = DATA_UNAVAILABLE
        result.reason = reason
        return result

    result.fetched = len(raw_items)
    for raw in raw_items:
        try:
            record = provider.normalize(raw)
            provider.validate(record)
        except InvalidRecord as error:
            result.rejected += 1
            logger.info(
                "record rejected at normalize",
                extra={"source": provider.name, "reason": str(error)},
            )
            continue

        series = catalog.get(getattr(record, "series_key", "") or "")
        previous = None
        if series is not None and record.kind == "economic_observation" and record.period_at:
            previous = await _previous_value(session, series.id, record.period_at)
        elif series is not None and record.kind == "market_observation" and record.observed_at:
            previous = await _previous_market_price(session, series.id, record.observed_at)

        verdict = validate_record(
            record,
            now=now,
            series=series.meta if series else None,
            previous_value=previous,
        )
        if verdict.rejected:
            result.rejected += 1
            continue

        digest = content_hash(record)
        raw_event_id = await _insert_raw_event(
            session, source.id, record, digest, str(verdict.status), now
        )
        if raw_event_id is None:
            result.duplicates += 1
            continue

        await _store_projection(
            session,
            record,
            source_id=source.id,
            raw_event_id=raw_event_id,
            digest=digest,
            status=str(verdict.status),
            now=now,
            series=series,
        )
        result.stored += 1
        if verdict.status is not ValidationStatus.VALID:
            result.labeled[str(verdict.status)] = result.labeled.get(str(verdict.status), 0) + 1

    _mark_source(source, "ok", None, now)
    await session.commit()
    logger.info(
        "ingested source",
        extra={
            "source": provider.name,
            "fetched": result.fetched,
            "stored": result.stored,
            "duplicates": result.duplicates,
            "rejected": result.rejected,
        },
    )
    return result
