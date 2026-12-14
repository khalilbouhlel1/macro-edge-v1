from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.data.quality import (
    SeriesMeta,
    ValidationStatus,
    content_hash,
    validate_record,
)
from app.data.records import (
    EconomicEventRecord,
    EconomicObservationRecord,
    MarketObservationRecord,
)

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
SERIES = SeriesMeta(
    series_key="TEST",
    unit="percent",
    currency=None,
    max_age_hours=48,
    plausible_min=Decimal("0"),
    plausible_max=Decimal("10"),
    max_step_change=Decimal("1"),
)


def observation(**overrides):  # type: ignore[no-untyped-def]
    values = {
        "series_key": "TEST",
        "period_at": NOW - timedelta(hours=1),
        "value": Decimal("4.5"),
        "unit": "percent",
    }
    values.update(overrides)
    return EconomicObservationRecord(**values)


def test_valid_record() -> None:
    result = validate_record(observation(), now=NOW, series=SERIES)
    assert result.status is ValidationStatus.VALID


def test_missing_timestamp_is_rejected() -> None:
    result = validate_record(observation(period_at=None), now=NOW, series=SERIES)
    assert result.status is ValidationStatus.REJECTED


def test_future_publication_is_rejected() -> None:
    result = validate_record(
        observation(published_at=NOW + timedelta(days=1)), now=NOW, series=SERIES
    )
    assert result.status is ValidationStatus.REJECTED


def test_unit_mismatch_is_rejected() -> None:
    result = validate_record(observation(unit="USD"), now=NOW, series=SERIES)
    assert result.status is ValidationStatus.REJECTED


def test_out_of_range_is_suspect() -> None:
    result = validate_record(observation(value=Decimal("99")), now=NOW, series=SERIES)
    assert result.status is ValidationStatus.SUSPECT


def test_step_change_is_suspect() -> None:
    result = validate_record(
        observation(), now=NOW, series=SERIES, previous_value=Decimal("2.0")
    )
    assert result.status is ValidationStatus.SUSPECT


def test_stale_is_labeled_not_dropped() -> None:
    result = validate_record(
        observation(period_at=NOW - timedelta(hours=100)), now=NOW, series=SERIES
    )
    assert result.status is ValidationStatus.STALE


def test_incomplete_event_is_labeled() -> None:
    event = EconomicEventRecord(
        event_name="CPI",
        currency="USD",
        scheduled_at=NOW,
        actual=Decimal("3.1"),
        forecast=None,
        previous=Decimal("3.0"),
    )
    result = validate_record(event, now=NOW)
    assert result.status is ValidationStatus.INCOMPLETE


def test_content_hash_includes_vintage_and_is_stable() -> None:
    first = observation(vintage="2026-12-01")
    revised = observation(vintage="2026-12-13")
    assert content_hash(first) == content_hash(observation(vintage="2026-12-01"))
    assert content_hash(first) != content_hash(revised)


def test_market_record_uses_price_for_range_checks() -> None:
    market = MarketObservationRecord(
        symbol="BTCUSD",
        observed_at=NOW - timedelta(minutes=5),
        price=Decimal("100"),
        currency="USD",
    )
    series = SeriesMeta(
        series_key="BTCUSDT",
        unit="price",
        currency="USD",
        max_age_hours=2,
        plausible_max=Decimal("10"),
    )
    result = validate_record(market, now=NOW, series=series)
    assert result.status is ValidationStatus.SUSPECT
