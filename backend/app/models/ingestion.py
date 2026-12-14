"""Ingestion tables: raw events and their typed projections.

Every record is deduplicated on ``(source_id, content_hash)``; a revision gets
a new hash because the vintage is part of the hashed content, so revisions are
kept instead of overwritten.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

VALIDATION_STATUSES = ("valid", "stale", "suspect", "incomplete")


class RawDataEvent(Base):
    __tablename__ = "raw_data_events"
    __table_args__ = (
        UniqueConstraint("source_id", "content_hash", name="uq_raw_data_events_source_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    external_id: Mapped[str | None] = mapped_column(String(200), default=None)
    content_hash: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str | None] = mapped_column(String(1000), default=None)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    validation_status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (
        UniqueConstraint("source_id", "content_hash", name="uq_news_articles_source_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    raw_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_data_events.id"), default=None
    )
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64))
    validation_status: Mapped[str] = mapped_column(String(20))


class EconomicEvent(Base):
    __tablename__ = "economic_events"
    __table_args__ = (
        UniqueConstraint("source_id", "content_hash", name="uq_economic_events_source_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    raw_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_data_events.id"), default=None
    )
    event_name: Mapped[str] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(10))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    importance: Mapped[str] = mapped_column(String(10))
    actual: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    forecast: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    previous: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    revised_previous: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    unit: Mapped[str | None] = mapped_column(String(30), default=None)
    source_url: Mapped[str | None] = mapped_column(String(1000), default=None)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    vintage: Mapped[str | None] = mapped_column(String(30), default=None)
    content_hash: Mapped[str] = mapped_column(String(64))
    validation_status: Mapped[str] = mapped_column(String(20))


class EconomicObservation(Base):
    __tablename__ = "economic_observations"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "content_hash", name="uq_economic_observations_source_hash"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    raw_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_data_events.id"), default=None
    )
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("series_catalog.id"), default=None
    )
    period_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    value: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    unit: Mapped[str] = mapped_column(String(30))
    currency: Mapped[str | None] = mapped_column(String(10), default=None)
    vintage: Mapped[str | None] = mapped_column(String(30), default=None)
    content_hash: Mapped[str] = mapped_column(String(64))
    validation_status: Mapped[str] = mapped_column(String(20))


class MarketObservation(Base):
    __tablename__ = "market_observations"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "content_hash", name="uq_market_observations_source_hash"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    raw_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_data_events.id"), default=None
    )
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("series_catalog.id"), default=None
    )
    symbol: Mapped[str] = mapped_column(String(16))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    price: Mapped[Decimal] = mapped_column(Numeric(20, 8))
    volume: Mapped[Decimal | None] = mapped_column(Numeric(30, 8), default=None)
    unit: Mapped[str] = mapped_column(String(30))
    currency: Mapped[str | None] = mapped_column(String(10), default=None)
    vintage: Mapped[str | None] = mapped_column(String(30), default=None)
    content_hash: Mapped[str] = mapped_column(String(64))
    validation_status: Mapped[str] = mapped_column(String(20))
