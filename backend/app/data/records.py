"""Normalized records emitted by data providers.

Providers fetch raw payloads and normalize them into one of these records.
Every record carries what the source said plus provenance; the ingestion
pipeline adds the content hash, dedupe and database rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any


class RecordKind(StrEnum):
    NEWS = "news"
    ECONOMIC_EVENT = "economic_event"
    ECONOMIC_OBSERVATION = "economic_observation"
    MARKET_OBSERVATION = "market_observation"


@dataclass(frozen=True)
class NewsRecord:
    kind: RecordKind = field(default=RecordKind.NEWS, init=False)
    title: str = ""
    url: str = ""
    summary: str | None = None
    published_at: datetime | None = None
    observed_at: datetime | None = None
    external_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EconomicEventRecord:
    kind: RecordKind = field(default=RecordKind.ECONOMIC_EVENT, init=False)
    event_name: str = ""
    currency: str | None = None
    scheduled_at: datetime | None = None
    importance: str = "unknown"
    actual: Decimal | None = None
    forecast: Decimal | None = None
    previous: Decimal | None = None
    revised_previous: Decimal | None = None
    unit: str | None = None
    source_url: str | None = None
    published_at: datetime | None = None
    observed_at: datetime | None = None
    vintage: str | None = None
    external_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EconomicObservationRecord:
    kind: RecordKind = field(default=RecordKind.ECONOMIC_OBSERVATION, init=False)
    series_key: str = ""
    period_at: datetime | None = None
    value: Decimal | None = None
    unit: str | None = None
    currency: str | None = None
    vintage: str | None = None
    published_at: datetime | None = None
    observed_at: datetime | None = None
    external_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MarketObservationRecord:
    kind: RecordKind = field(default=RecordKind.MARKET_OBSERVATION, init=False)
    symbol: str = ""
    observed_at: datetime | None = None
    price: Decimal | None = None
    volume: Decimal | None = None
    unit: str = "price"
    currency: str | None = None
    vintage: str | None = None
    external_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


Record = NewsRecord | EconomicEventRecord | EconomicObservationRecord | MarketObservationRecord
