"""Strict contracts for agent output (docs/spec/contracts.md)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StatementType(StrEnum):
    FACT = "fact"
    INTERPRETATION = "interpretation"
    PREDICTION = "prediction"


class Horizon(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class Direction(StrEnum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    MIXED = "mixed"
    INSUFFICIENT_DATA = "insufficient_data"


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT_DATA = "insufficient_data"


class FactorStatus(StrEnum):
    SUPPORTIVE = "supportive"
    CONTRADICTORY = "contradictory"
    NEUTRAL = "neutral"
    MISSING = "missing"


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alias: str
    relevance: str = Field(pattern="^(high|medium|low)$")
    relationship: str = Field(pattern="^(supports|contradicts|context)$")


class AgentFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str
    asset: str | None = None
    direction: Direction
    statement_type: StatementType
    statement: str
    importance: str
    confidence: Confidence | None = None
    evidence: list[EvidenceReference] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class FactorCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    factor: str
    status: FactorStatus
    evidence: list[str] = Field(default_factory=list)


class AgentOutput(BaseModel):
    """What the model must return; the agent adds run metadata afterwards."""

    model_config = ConfigDict(extra="forbid")

    data_freshness: str
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    factor_checks: list[FactorCheck] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AgentReport(AgentOutput):
    """The persisted report: model output plus deterministic run metadata."""

    run_id: UUID
    agent_key: str
    created_at: datetime
    prompt_version: str


class PreliminaryAssessment(BaseModel):
    """One specialist view per asset and horizon."""

    model_config = ConfigDict(extra="forbid")

    asset: str
    horizon: Horizon
    direction: Direction
    confidence: Confidence
    summary: str
    evidence: list[EvidenceReference] = Field(default_factory=list)
    factors_missing: list[str] = Field(default_factory=list)


class SpecialistOutput(AgentOutput):
    assessments: list[PreliminaryAssessment] = Field(default_factory=list)


class SpecialistReport(AgentReport):
    assessments: list[PreliminaryAssessment] = Field(default_factory=list)
