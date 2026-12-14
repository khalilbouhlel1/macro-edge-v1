"""Computed features: pure arithmetic over stored values.

Models never do arithmetic; every number they see is computed here in code.
Functions return None when an input is missing (DATA_UNAVAILABLE downstream).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal


def data_surprise(actual: Decimal | None, forecast: Decimal | None) -> Decimal | None:
    """Actual minus forecast for a release."""
    if actual is None or forecast is None:
        return None
    return actual - forecast


def change_vs_previous(latest: Decimal | None, previous: Decimal | None) -> Decimal | None:
    if latest is None or previous is None:
        return None
    return latest - previous


def change_vs_revised_previous(
    latest: Decimal | None, revised_previous: Decimal | None
) -> Decimal | None:
    if latest is None or revised_previous is None:
        return None
    return latest - revised_previous


def yield_spread(nominal_yield: Decimal | None, real_yield: Decimal | None) -> Decimal | None:
    """Nominal minus real yield (breakeven-inflation proxy)."""
    if nominal_yield is None or real_yield is None:
        return None
    return nominal_yield - real_yield


def rate_differential(rate_a: Decimal | None, rate_b: Decimal | None) -> Decimal | None:
    """Policy-rate differential between two currency legs (a minus b)."""
    if rate_a is None or rate_b is None:
        return None
    return rate_a - rate_b


def z_score(values: Sequence[Decimal], *, window: int | None = None) -> Decimal | None:
    """How many population standard deviations the latest value is from the mean."""
    series = list(values[-window:]) if window is not None else list(values)
    if len(series) < 2:
        return None
    mean = sum(series) / Decimal(len(series))
    variance = sum((value - mean) ** 2 for value in series) / Decimal(len(series))
    if variance == 0:
        return None
    return (series[-1] - mean) / variance.sqrt()


def week_over_week(points: Sequence[tuple[datetime, Decimal]]) -> Decimal | None:
    """Latest value minus the most recent value at least 7 days older."""
    if not points:
        return None
    latest_at, latest_value = max(points, key=lambda point: point[0])
    cutoff = latest_at - timedelta(days=7)
    earlier = [point for point in points if point[0] <= cutoff]
    if not earlier:
        return None
    _, earlier_value = max(earlier, key=lambda point: point[0])
    return latest_value - earlier_value
