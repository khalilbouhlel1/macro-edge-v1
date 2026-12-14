"""Evidence endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ApiError
from app.models import DataSource, EvidenceItem

router = APIRouter(prefix="/evidence", tags=["evidence"])


class EvidenceOut(BaseModel):
    id: UUID
    evidence_type: str
    feature_key: str | None
    statement: str
    source: str
    source_url: str
    published_at: datetime | None
    observed_at: datetime
    retrieved_at: datetime
    quality: str
    verification_status: str


@router.get("/{evidence_id}", response_model=EvidenceOut)
async def get_evidence(
    evidence_id: UUID, session: AsyncSession = Depends(get_session)
) -> EvidenceOut:
    row = (
        await session.execute(
            select(EvidenceItem, DataSource.name)
            .join(DataSource, EvidenceItem.source_id == DataSource.id)
            .where(EvidenceItem.id == evidence_id)
        )
    ).one_or_none()
    if row is None:
        raise ApiError(404, "EVIDENCE_NOT_FOUND", f"No evidence with id {evidence_id}")
    item, source_name = row
    return EvidenceOut(
        id=item.id,
        evidence_type=item.evidence_type,
        feature_key=item.feature_key,
        statement=item.statement,
        source=source_name,
        source_url=item.source_url,
        published_at=item.published_at,
        observed_at=item.observed_at,
        retrieved_at=item.retrieved_at,
        quality=item.quality,
        verification_status=item.verification_status,
    )
