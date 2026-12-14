"""Store computed features as evidence items.

Only features whose inputs exist are produced. Each feature inherits the
quality label of the data it was computed from.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.evidence.drafts import EvidenceDraft
from app.evidence.store import store_drafts
from app.features.compute import (
    change_vs_previous,
    data_surprise,
    yield_spread,
    z_score,
)
from app.models import DataSource, EconomicEvent, EconomicObservation, SeriesCatalog

Z_SCORE_WINDOW = 20
YIELD_SPREAD_KEYS = ("DGS10", "DFII10")

_QUALITY_ORDER = {"valid": 0, "stale": 1, "suspect": 2, "incomplete": 3}


def _worse_quality(first: str, second: str) -> str:
    return max((first, second), key=lambda quality: _QUALITY_ORDER.get(quality, 9))


async def build_feature_evidence(
    session: AsyncSession, *, now: datetime | None = None
) -> tuple[int, int]:
    """Compute surprise, change and z-score per series plus the 10y yield spread."""
    now = now or datetime.now(UTC)
    base_urls = dict((await session.execute(select(DataSource.id, DataSource.base_url))).all())
    drafts: list[EvidenceDraft] = []

    events = (await session.scalars(select(EconomicEvent))).all()
    for event in events:
        surprise = data_surprise(event.actual, event.forecast)
        if surprise is None:
            continue
        drafts.append(
            EvidenceDraft(
                source_id=event.source_id,
                raw_event_id=event.raw_event_id,
                evidence_type="feature",
                feature_key="data_surprise",
                statement=(
                    f"Data surprise for {event.event_name}: actual {event.actual} "
                    f"minus forecast {event.forecast} = {surprise}"
                ),
                source_url=event.source_url or base_urls[event.source_id],
                published_at=event.published_at,
                observed_at=event.observed_at or event.scheduled_at,
                retrieved_at=now,
                quality=event.validation_status,
            )
        )

    rows = (
        await session.execute(
            select(EconomicObservation, SeriesCatalog)
            .join(SeriesCatalog, EconomicObservation.series_id == SeriesCatalog.id)
            .order_by(EconomicObservation.series_id, EconomicObservation.period_at)
        )
    ).all()
    by_series: dict = {}
    for observation, series in rows:
        by_series.setdefault(series.id, (series, []))[1].append(observation)

    latest_by_key: dict[str, tuple[SeriesCatalog, EconomicObservation]] = {}
    for series, observations in by_series.values():
        latest, previous = observations[-1], observations[-2] if len(observations) > 1 else None
        latest_by_key[series.series_key] = (series, latest)
        common = dict(
            source_id=latest.source_id,
            series_id=series.id,
            raw_event_id=latest.raw_event_id,
            evidence_type="feature",
            source_url=base_urls[latest.source_id],
            published_at=latest.published_at,
            observed_at=latest.period_at,
            retrieved_at=now,
            quality=latest.validation_status,
        )
        change = change_vs_previous(latest.value, previous.value if previous is not None else None)
        if change is not None:
            drafts.append(
                EvidenceDraft(
                    **common,
                    feature_key="change_vs_previous",
                    statement=(
                        f"{series.series_key} change vs previous: {latest.value} "
                        f"minus {previous.value} = {change}"
                    ),
                )
            )
        score = z_score([observation.value for observation in observations], window=Z_SCORE_WINDOW)
        if score is not None:
            window_size = min(len(observations), Z_SCORE_WINDOW)
            drafts.append(
                EvidenceDraft(
                    **common,
                    feature_key=f"z_score_{Z_SCORE_WINDOW}",
                    statement=(
                        f"{series.series_key} z-score over {window_size} observations: "
                        f"{score:.4f} (latest {latest.value})"
                    ),
                )
            )

    nominal = latest_by_key.get(YIELD_SPREAD_KEYS[0])
    real = latest_by_key.get(YIELD_SPREAD_KEYS[1])
    if nominal is not None and real is not None:
        nominal_series, nominal_obs = nominal
        _, real_obs = real
        spread = yield_spread(nominal_obs.value, real_obs.value)
        if spread is not None:
            drafts.append(
                EvidenceDraft(
                    source_id=nominal_obs.source_id,
                    series_id=nominal_series.id,
                    evidence_type="feature",
                    feature_key="yield_spread_10y",
                    statement=(
                        f"10-year yield spread ({YIELD_SPREAD_KEYS[0]} minus "
                        f"{YIELD_SPREAD_KEYS[1]}): {nominal_obs.value} minus "
                        f"{real_obs.value} = {spread}"
                    ),
                    source_url=base_urls[nominal_obs.source_id],
                    observed_at=max(nominal_obs.period_at, real_obs.period_at),
                    retrieved_at=now,
                    quality=_worse_quality(
                        nominal_obs.validation_status, real_obs.validation_status
                    ),
                )
            )

    stored, duplicates = await store_drafts(session, drafts)
    await session.commit()
    return stored, duplicates
