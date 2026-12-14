from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.features import (
    change_vs_previous,
    change_vs_revised_previous,
    data_surprise,
    rate_differential,
    week_over_week,
    yield_spread,
    z_score,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def test_data_surprise_is_actual_minus_forecast() -> None:
    assert data_surprise(Decimal("120"), Decimal("100")) == Decimal("20")
    assert data_surprise(Decimal("90"), Decimal("100")) == Decimal("-10")
    assert data_surprise(None, Decimal("100")) is None
    assert data_surprise(Decimal("100"), None) is None


def test_change_vs_previous() -> None:
    assert change_vs_previous(Decimal("5.5"), Decimal("5.0")) == Decimal("0.5")
    assert change_vs_previous(Decimal("5.5"), None) is None


def test_change_vs_revised_previous_uses_the_revision() -> None:
    assert change_vs_revised_previous(Decimal("5.5"), Decimal("4.8")) == Decimal("0.7")
    assert change_vs_revised_previous(None, Decimal("4.8")) is None


def test_yield_spread_is_nominal_minus_real() -> None:
    assert yield_spread(Decimal("4.25"), Decimal("1.75")) == Decimal("2.50")
    assert yield_spread(Decimal("4.25"), None) is None


def test_rate_differential_between_legs() -> None:
    assert rate_differential(Decimal("4.50"), Decimal("3.25")) == Decimal("1.25")
    assert rate_differential(None, Decimal("3.25")) is None


def test_z_score_known_values() -> None:
    # mean 5, population stdev 2, latest 9 -> (9 - 5) / 2 = 2
    values = [Decimal(v) for v in ("2", "4", "4", "4", "5", "5", "7", "9")]
    assert z_score(values) == Decimal("2")


def test_z_score_window_uses_only_recent_values() -> None:
    # window [1, 5]: mean 3, stdev 2, latest 5 -> 1
    values = [Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1"), Decimal("5")]
    assert z_score(values, window=2) == Decimal("1")


def test_z_score_needs_variation() -> None:
    assert z_score([Decimal("3")]) is None
    assert z_score([Decimal("3"), Decimal("3"), Decimal("3")]) is None


def test_week_over_week_uses_the_most_recent_older_point() -> None:
    points = [
        (NOW - timedelta(days=14), Decimal("100")),
        (NOW - timedelta(days=7), Decimal("105")),
        (NOW, Decimal("110")),
    ]
    # latest 110, cutoff 7 days back: the most recent older point is 105
    assert week_over_week(points) == Decimal("5")


def test_week_over_week_without_older_data() -> None:
    assert week_over_week([(NOW, Decimal("110"))]) is None
    assert week_over_week([]) is None
