"""Debate contracts: challenges, responses and their resolution."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ResolutionOutcome(StrEnum):
    REBUTTED_WITH_EVIDENCE = "rebutted_with_evidence"
    ACCEPTED_AND_REVISED = "accepted_and_revised"
    LIMITATION_DOCUMENTED = "limitation_documented"
    DATA_MISSING = "data_missing"


class Challenge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_id: str
    asset: str
    target_finding: str
    severity: Severity
    claim: str
    evidence: list[str] = Field(default_factory=list)
    required_action: str


class Response(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_id: str
    outcome: ResolutionOutcome
    evidence: list[str] = Field(default_factory=list)
    limitation: str | None = None
    revised_finding: str | None = None


class ContrarianOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenges: list[Challenge] = Field(default_factory=list)


class ResponseOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    responses: list[Response] = Field(default_factory=list)


class ContrarianReport(BaseModel):
    challenges: list[Challenge] = Field(default_factory=list)
    run_id: object
    agent_key: str
    created_at: object
    prompt_version: str


class ResponseReport(BaseModel):
    responses: list[Response] = Field(default_factory=list)
    run_id: object
    agent_key: str
    created_at: object
    prompt_version: str


def resolution_state(response: Response) -> str:
    """Resolved only by citing evidence or documenting a limitation."""
    if response.outcome in (
        ResolutionOutcome.REBUTTED_WITH_EVIDENCE,
        ResolutionOutcome.ACCEPTED_AND_REVISED,
    ):
        return "resolved" if response.evidence else "unresolved"
    if response.outcome is ResolutionOutcome.LIMITATION_DOCUMENTED:
        return "resolved" if response.limitation else "unresolved"
    return "unresolved"


def open_challenges(challenges: list[dict], responses: list[dict]) -> list[dict]:
    """High/medium challenges without a resolving response."""
    resolved_ids = {
        response["challenge_id"]
        for response in responses
        if response.get("resolution_state") == "resolved"
    }
    return [
        challenge
        for challenge in challenges
        if challenge["severity"] in (Severity.HIGH, Severity.MEDIUM)
        and challenge["challenge_id"] not in resolved_ids
    ]
