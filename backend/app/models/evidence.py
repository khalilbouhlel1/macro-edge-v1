"""Evidence tables: evidence items and the per-asset required-factors checklist."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EvidenceItem(Base):
    __tablename__ = "evidence_items"
    __table_args__ = (
        UniqueConstraint("source_id", "content_hash", name="uq_evidence_items_source_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    raw_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("raw_data_events.id"), default=None
    )
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("series_catalog.id"), default=None
    )
    evidence_type: Mapped[str] = mapped_column(String(30))
    feature_key: Mapped[str | None] = mapped_column(String(50), default=None)
    statement: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(String(1000))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    quality: Mapped[str] = mapped_column(String(20))
    verification_status: Mapped[str] = mapped_column(
        String(20), default="unverified", server_default=text("'unverified'")
    )
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssetFactor(Base):
    __tablename__ = "asset_factors"
    __table_args__ = (
        UniqueConstraint("asset_id", "factor_key", name="uq_asset_factors_asset_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assets.id"))
    factor_key: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    critical: Mapped[bool] = mapped_column(default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
