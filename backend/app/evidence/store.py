"""Persisting evidence drafts (shared by extraction and features)."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.evidence.drafts import EvidenceDraft
from app.models import EvidenceItem


async def store_drafts(session: AsyncSession, drafts: Iterable[EvidenceDraft]) -> tuple[int, int]:
    """Insert drafts, skipping duplicates. Returns (stored, duplicates).

    The caller owns the transaction.
    """
    stored = duplicates = 0
    for draft in drafts:
        statement = (
            pg_insert(EvidenceItem)
            .values(
                source_id=draft.source_id,
                raw_event_id=draft.raw_event_id,
                series_id=draft.series_id,
                evidence_type=draft.evidence_type,
                feature_key=draft.feature_key,
                statement=draft.statement,
                source_url=draft.source_url,
                published_at=draft.published_at,
                observed_at=draft.observed_at,
                retrieved_at=draft.retrieved_at,
                quality=draft.quality,
                content_hash=draft.content_hash,
            )
            .on_conflict_do_nothing(index_elements=["source_id", "content_hash"])
            .returning(EvidenceItem.id)
        )
        if (await session.execute(statement)).scalar_one_or_none() is None:
            duplicates += 1
        else:
            stored += 1
    return stored, duplicates
