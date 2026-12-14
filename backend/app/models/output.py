"""Output tables (append-only): macro assessments, scenarios and outcomes."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class MacroAssessment(Base):
    __tablename__ = "macro_assessments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analysis_runs.id"))
    asset: Mapped[str] = mapped_column(String(16))
    horizon: Mapped[str] = mapped_column(String(10))
    direction: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(20))
    summary: Mapped[str] = mapped_column(Text)
    supporting_evidence: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    contradictory_evidence: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    unresolved_disagreements: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    factor_checks: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    strategist_output: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    validation_errors: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("macro_assessments.id"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MarketScenario(Base):
    __tablename__ = "market_scenarios"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "scenario_type", name="uq_market_scenarios_assessment_type"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("macro_assessments.id"))
    scenario_type: Mapped[str] = mapped_column(String(10))
    confidence: Mapped[str] = mapped_column(String(20))
    conditions: Mapped[str] = mapped_column(Text)
    confirmation: Mapped[str] = mapped_column(Text)
    invalidation: Mapped[str] = mapped_column(Text)
    evidence_aliases: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AssessmentOutcome(Base):
    __tablename__ = "assessment_outcomes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("macro_assessments.id"))
    horizon_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    realized_move: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
