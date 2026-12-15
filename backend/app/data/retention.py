"""Retention: prune raw payloads but keep hashes and normalized rows."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RawDataEvent

logger = logging.getLogger(__name__)

PRUNED_PAYLOAD = {"pruned": True}


async def prune_raw_payloads(session: AsyncSession, *, cutoff: datetime) -> int:
    """Replace payloads retrieved before the cutoff with a pruned marker."""
    result = await session.execute(
        update(RawDataEvent)
        .where(RawDataEvent.retrieved_at < cutoff, RawDataEvent.payload != PRUNED_PAYLOAD)
        .values(payload=PRUNED_PAYLOAD)
    )
    await session.commit()
    pruned = result.rowcount or 0
    logger.info("pruned raw payloads", extra={"pruned": pruned, "cutoff": cutoff.isoformat()})
    return pruned
