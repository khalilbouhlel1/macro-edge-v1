"""Evidence extraction from ingested articles, releases and observations."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.evidence.drafts import EvidenceDraft
from app.evidence.store import store_drafts
from app.models import (
    DataSource,
    EconomicEvent,
    EconomicObservation,
    MarketObservation,
    NewsArticle,
    SeriesCatalog,
)

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    stored: int = 0
    duplicates: int = 0
    by_type: dict[str, int] | None = None

    def __post_init__(self) -> None:
        if self.by_type is None:
            self.by_type = {}


def _fmt(value: object | None) -> str:
    return "n/a" if value is None else str(value)


def _day(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d") if value else "unknown date"


def draft_from_news(article: NewsArticle, *, source: DataSource) -> EvidenceDraft:
    observed_at = article.observed_at or article.published_at or article.retrieved_at
    return EvidenceDraft(
        source_id=source.id,
        raw_event_id=article.raw_event_id,
        evidence_type="news",
        statement=article.title,
        source_url=article.url,
        published_at=article.published_at,
        observed_at=observed_at,
        retrieved_at=article.retrieved_at,
        quality=article.validation_status,
    )


def draft_from_event(event: EconomicEvent, *, source: DataSource) -> EvidenceDraft:
    values = (
        f"actual {_fmt(event.actual)}, forecast {_fmt(event.forecast)}, "
        f"previous {_fmt(event.previous)}, revised previous {_fmt(event.revised_previous)}"
    )
    statement = (
        f"{event.event_name} ({event.currency}) scheduled {_day(event.scheduled_at)}: {values}"
    )
    return EvidenceDraft(
        source_id=source.id,
        raw_event_id=event.raw_event_id,
        evidence_type="economic_event",
        statement=statement,
        source_url=event.source_url or source.base_url,
        published_at=event.published_at,
        observed_at=event.observed_at or event.scheduled_at,
        retrieved_at=event.retrieved_at,
        quality=event.validation_status,
    )


def draft_from_observation(
    observation: EconomicObservation,
    *,
    source: DataSource,
    series: SeriesCatalog | None,
) -> EvidenceDraft:
    name = series.series_key if series else "unlisted series"
    statement = (
        f"{name}: {observation.value} {observation.unit} for period {_day(observation.period_at)}"
    )
    return EvidenceDraft(
        source_id=source.id,
        raw_event_id=observation.raw_event_id,
        series_id=observation.series_id,
        evidence_type="economic_observation",
        statement=statement,
        source_url=source.base_url,
        published_at=observation.published_at,
        observed_at=observation.period_at,
        retrieved_at=observation.retrieved_at,
        quality=observation.validation_status,
    )


def draft_from_market(
    observation: MarketObservation,
    *,
    source: DataSource,
    series: SeriesCatalog | None,
) -> EvidenceDraft:
    name = series.series_key if series else observation.symbol
    currency = observation.currency or ""
    statement = (
        f"{name} ({observation.symbol}) price {observation.price} {currency} "
        f"observed {observation.observed_at.isoformat()}"
    ).strip()
    return EvidenceDraft(
        source_id=source.id,
        raw_event_id=observation.raw_event_id,
        series_id=observation.series_id,
        evidence_type="market_observation",
        statement=statement,
        source_url=source.base_url,
        observed_at=observation.observed_at,
        retrieved_at=observation.retrieved_at,
        quality=observation.validation_status,
    )


async def extract_evidence(
    session: AsyncSession, *, now: datetime | None = None
) -> ExtractionResult:
    """Turn ingested rows into evidence items, idempotently."""
    _ = now  # extraction keeps each row's own retrieval timestamp
    drafts: list[EvidenceDraft] = []

    for article, source in await session.execute(
        select(NewsArticle, DataSource).join(DataSource, NewsArticle.source_id == DataSource.id)
    ):
        drafts.append(draft_from_news(article, source=source))

    for event, source in await session.execute(
        select(EconomicEvent, DataSource).join(DataSource, EconomicEvent.source_id == DataSource.id)
    ):
        drafts.append(draft_from_event(event, source=source))

    for observation, source, series in await session.execute(
        select(EconomicObservation, DataSource, SeriesCatalog)
        .join(DataSource, EconomicObservation.source_id == DataSource.id)
        .outerjoin(SeriesCatalog, EconomicObservation.series_id == SeriesCatalog.id)
    ):
        drafts.append(draft_from_observation(observation, source=source, series=series))

    for observation, source, series in await session.execute(
        select(MarketObservation, DataSource, SeriesCatalog)
        .join(DataSource, MarketObservation.source_id == DataSource.id)
        .outerjoin(SeriesCatalog, MarketObservation.series_id == SeriesCatalog.id)
    ):
        drafts.append(draft_from_market(observation, source=source, series=series))

    result = ExtractionResult()
    for draft in drafts:
        result.by_type[draft.evidence_type] = result.by_type.get(draft.evidence_type, 0) + 1
    result.stored, result.duplicates = await store_drafts(session, drafts)
    await session.commit()
    logger.info(
        "extracted evidence",
        extra={"stored": result.stored, "duplicates": result.duplicates},
    )
    return result
