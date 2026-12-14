"""Strategist output contracts: assessments and the three scenarios each."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.agent import (
    Confidence,
    Direction,
    EvidenceReference,
    FactorCheck,
    Horizon,
)


class ScenarioType(StrEnum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


class MarketScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_type: ScenarioType
    confidence: Confidence
    conditions: str
    confirmation: str
    invalidation: str
    evidence: list[EvidenceReference] = Field(default_factory=list)


class AssetAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset: str
    horizon: Horizon
    direction: Direction
    confidence: Confidence
    summary: str
    supporting_evidence: list[str] = Field(default_factory=list)
    contradictory_evidence: list[str] = Field(default_factory=list)
    unresolved_disagreements: list[str] = Field(default_factory=list)
    factor_checks: list[FactorCheck] = Field(default_factory=list)
    scenarios: list[MarketScenario] = Field(default_factory=list)


class StrategistOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    assessments: list[AssetAssessment] = Field(default_factory=list)


class StrategistReport(StrategistOutput):
    run_id: UUID
    agent_key: str
    created_at: datetime
    prompt_version: str
