"""Analysis runs, findings and debate persistence."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

ACTIVE_STATUSES = ("queued", "running")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        Index(
            "uq_analysis_runs_active_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    idempotency_key: Mapped[str] = mapped_column(String(64))
    trigger_type: Mapped[str] = mapped_column(String(20))
    assets: Mapped[list[Any]] = mapped_column(JSONB)
    horizons: Mapped[list[Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(
        String(20), default="queued", server_default=text("'queued'")
    )
    degraded: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    degraded_reasons: Mapped[list[Any]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    warnings: Mapped[list[Any]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    debate_round: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class AgentFinding(Base):
    __tablename__ = "agent_findings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analysis_runs.id"))
    finding_key: Mapped[str] = mapped_column(String(120))
    agent_key: Mapped[str] = mapped_column(String(50))
    asset: Mapped[str | None] = mapped_column(String(16), default=None)
    horizon: Mapped[str | None] = mapped_column(String(10), default=None)
    direction: Mapped[str] = mapped_column(String(20))
    statement_type: Mapped[str] = mapped_column(String(20))
    statement: Mapped[str] = mapped_column(Text)
    importance: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str | None] = mapped_column(String(20), default=None)
    evidence_aliases: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    verification_status: Mapped[str] = mapped_column(String(20))
    verifier_notes: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DebateRound(Base):
    __tablename__ = "debate_rounds"
    __table_args__ = (
        UniqueConstraint("run_id", "round_number", name="uq_debate_rounds_run_round"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("analysis_runs.id"))
    round_number: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DebateMessage(Base):
    __tablename__ = "debate_messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    round_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("debate_rounds.id"))
    role: Mapped[str] = mapped_column(String(10))  # challenge | response
    challenge_id: Mapped[str] = mapped_column(String(80))
    target_finding_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_findings.id"), default=None
    )
    asset: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str | None] = mapped_column(String(10), default=None)
    claim: Mapped[str | None] = mapped_column(Text, default=None)
    evidence_aliases: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    required_action: Mapped[str | None] = mapped_column(Text, default=None)
    outcome: Mapped[str | None] = mapped_column(String(30), default=None)
    resolution_state: Mapped[str] = mapped_column(String(20))
    limitation: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
