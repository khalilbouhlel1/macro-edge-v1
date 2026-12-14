"""Data-quality validation driven by the series catalog.

Rejected records are dropped and never stored. Stale, suspect and incomplete
records are kept and labeled. Only the label travels with the record.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from app.data.records import Record


class ValidationStatus(StrEnum):
    VALID = "valid"
    STALE = "stale"
    SUSPECT = "suspect"
    INCOMPLETE = "incomplete"
    REJECTED = "rejected"


@dataclass(frozen=True)
class SeriesMeta:
    series_key: str
    unit: str
    currency: str | None
    max_age_hours: int
    plausible_min: Decimal | None = None
    plausible_max: Decimal | None = None
    max_step_change: Decimal | None = None
    critical: bool = False


@dataclass(frozen=True)
class ValidationResult:
    status: ValidationStatus
    reason: str | None = None

    @property
    def rejected(self) -> bool:
        return self.status is ValidationStatus.REJECTED


def canonical_payload(record: Record) -> dict[str, Any]:
    """The part of a record that identifies its content (dedupe key input)."""
    common: dict[str, Any] = {
        "kind": str(record.kind),
        "external_id": record.external_id,
    }
    if record.kind == "news":
        common.update(title=record.title, url=record.url, published_at=_iso(record.published_at))
    elif record.kind == "economic_event":
        common.update(
            event_name=record.event_name,
            currency=record.currency,
            scheduled_at=_iso(record.scheduled_at),
            actual=_decimal(record.actual),
            forecast=_decimal(record.forecast),
            previous=_decimal(record.previous),
            revised_previous=_decimal(record.revised_previous),
            vintage=record.vintage,
        )
    elif record.kind == "economic_observation":
        common.update(
            series_key=record.series_key,
            period_at=_iso(record.period_at),
            value=_decimal(record.value),
            vintage=record.vintage,
        )
    elif record.kind == "market_observation":
        common.update(
            symbol=record.symbol,
            observed_at=_iso(record.observed_at),
            price=_decimal(record.price),
            vintage=record.vintage,
        )
    return common


def content_hash(record: Record) -> str:
    text = json.dumps(canonical_payload(record), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def _decimal(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None


def _record_time(record: Record) -> datetime | None:
    if record.kind == "economic_event":
        return record.scheduled_at
    if record.kind == "economic_observation":
        return record.period_at
    return record.observed_at


def validate_record(
    record: Record,
    *,
    now: datetime,
    series: SeriesMeta | None = None,
    previous_value: Decimal | None = None,
) -> ValidationResult:
    """Apply the data-quality rules. Order matters: rejection first, labels after."""
    observed = _record_time(record)
    if observed is None:
        return ValidationResult(ValidationStatus.REJECTED, "missing timestamp")
    published_at = getattr(record, "published_at", None)
    if published_at is not None and published_at > now:
        return ValidationResult(ValidationStatus.REJECTED, "future publication date")

    if series is not None:
        record_unit = getattr(record, "unit", None)
        record_currency = getattr(record, "currency", None)
        if record_unit is not None and record_unit != series.unit:
            return ValidationResult(
                ValidationStatus.REJECTED,
                f"unit mismatch: {record_unit} != {series.unit}",
            )
        if record_currency is not None and record_currency != series.currency:
            return ValidationResult(
                ValidationStatus.REJECTED,
                f"currency mismatch: {record_currency} != {series.currency}",
            )
        value = getattr(record, "value", None)
        if value is None:
            value = getattr(record, "price", None)
        if value is not None:
            if series.plausible_min is not None and value < series.plausible_min:
                return ValidationResult(
                    ValidationStatus.SUSPECT, f"below plausible range: {value}"
                )
            if series.plausible_max is not None and value > series.plausible_max:
                return ValidationResult(
                    ValidationStatus.SUSPECT, f"above plausible range: {value}"
                )
            if (
                series.max_step_change is not None
                and previous_value is not None
                and abs(value - previous_value) > series.max_step_change
            ):
                return ValidationResult(
                    ValidationStatus.SUSPECT,
                    f"step change {abs(value - previous_value)} over {series.max_step_change}",
                )

    if record.kind == "economic_event" and (
        record.actual is None or record.forecast is None or record.previous is None
    ):
        return ValidationResult(
            ValidationStatus.INCOMPLETE, "release missing actual, forecast or previous"
        )

    if series is not None and series.max_age_hours > 0:
        age_hours = (now - observed).total_seconds() / 3600
        if age_hours > series.max_age_hours:
            return ValidationResult(
                ValidationStatus.STALE,
                f"older than {series.max_age_hours}h ({age_hours:.1f}h)",
            )

    return ValidationResult(ValidationStatus.VALID)
