"""Record realized outcomes at horizon end and report hit rate by confidence.

An outcome is only recorded when a market price exists for the asset at both
the assessment time and the horizon end: no price, no row - nothing is estimated.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AssessmentOutcome, MacroAssessment, MarketObservation

logger = logging.getLogger(__name__)

HORIZON_DAYS = {"short": 5, "medium": 28, "long": 90}
DIRECTIONAL = ("bullish", "bearish")


async def _price_at(session: AsyncSession, symbol: str, moment: datetime) -> Decimal | None:
    return await session.scalar(
        select(MarketObservation.price)
        .where(MarketObservation.symbol == symbol, MarketObservation.observed_at <= moment)
        .order_by(MarketObservation.observed_at.desc())
        .limit(1)
    )


async def record_outcomes(session: AsyncSession, *, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    recorded_ids = select(AssessmentOutcome.assessment_id)
    due = (
        await session.scalars(
            select(MacroAssessment).where(MacroAssessment.id.not_in(recorded_ids))
        )
    ).all()
    recorded = 0
    for assessment in due:
        horizon_end = assessment.created_at + timedelta(
            days=HORIZON_DAYS.get(assessment.horizon, HORIZON_DAYS["short"])
        )
        if horizon_end > now:
            continue
        start_price = await _price_at(session, assessment.asset, assessment.created_at)
        end_price = await _price_at(session, assessment.asset, horizon_end)
        if start_price is None or end_price is None:
            logger.info(
                "no outcome recorded: missing price",
                extra={"asset": assessment.asset, "assessment_id": str(assessment.id)},
            )
            continue
        session.add(
            AssessmentOutcome(
                assessment_id=assessment.id,
                horizon_end=horizon_end,
                realized_move=end_price - start_price,
            )
        )
        recorded += 1
    await session.commit()
    return recorded


async def hit_rate_by_confidence(session: AsyncSession) -> list[dict]:
    rows = (
        await session.execute(
            select(
                MacroAssessment.confidence,
                MacroAssessment.direction,
                AssessmentOutcome.realized_move,
            ).join(AssessmentOutcome, AssessmentOutcome.assessment_id == MacroAssessment.id)
        )
    ).all()
    stats: dict[str, dict] = {}
    for confidence, direction, move in rows:
        if direction not in DIRECTIONAL or move is None:
            continue
        entry = stats.setdefault(confidence, {"confidence": confidence, "total": 0, "hits": 0})
        entry["total"] += 1
        hit = move > 0 if direction == "bullish" else move < 0
        entry["hits"] += 1 if hit else 0
    return [
        {**entry, "hit_rate": entry["hits"] / entry["total"]}
        for entry in sorted(stats.values(), key=lambda item: item["confidence"])
    ]
