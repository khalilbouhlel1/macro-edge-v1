"""Reference table: series catalog with the quality limits per series."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SeriesCatalog(Base):
    __tablename__ = "series_catalog"
    __table_args__ = (
        UniqueConstraint("source_id", "series_key", name="uq_series_catalog_source_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("data_sources.id"))
    series_key: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(30))
    currency: Mapped[str | None] = mapped_column(String(10), default=None)
    frequency: Mapped[str] = mapped_column(String(20))
    max_age_hours: Mapped[int] = mapped_column(default=48)
    plausible_min: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    plausible_max: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    max_step_change: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    critical: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    enabled: Mapped[bool] = mapped_column(default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
