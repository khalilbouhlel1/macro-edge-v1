"""Serializable graph state.

Only ids, compact data, reports, challenges, responses and status flags live
here: no clients, sessions or raw payloads (docs/spec/contracts.md).
"""

from __future__ import annotations

from datetime import datetime
from typing import TypedDict

from app.agents.context import EvidenceView


class MacroState(TypedDict, total=False):
    run_id: str
    assets: list[str]
    horizons: list[str]
    evidence: list[dict]
    aliases: dict[str, str]
    findings: list[dict]
    shared_reports: list[dict]
    specialist_reports: list[dict]
    failures: list[dict]
    challenges: list[dict]
    round_challenges: list[dict]
    responses: list[dict]
    debate_round: int
    unresolved_disagreements: list[dict]
    degraded: bool
    degraded_reasons: list[str]
    warnings: list[str]
    status: str
    router_next: str
    strategist_output: dict
    sample_disagreements: list[str]
    validation_errors: list[dict]
    assessment_ids: list[str]


def initial_state(run_id: str, assets: list[str], horizons: list[str]) -> MacroState:
    return {
        "run_id": run_id,
        "assets": list(assets),
        "horizons": list(horizons),
        "evidence": [],
        "aliases": {},
        "findings": [],
        "shared_reports": [],
        "specialist_reports": [],
        "failures": [],
        "challenges": [],
        "round_challenges": [],
        "responses": [],
        "debate_round": 0,
        "unresolved_disagreements": [],
        "degraded": False,
        "degraded_reasons": [],
        "warnings": [],
        "status": "running",
    }


def evidence_to_state(views: list[EvidenceView]) -> list[dict]:
    return [
        {
            "alias": view.alias,
            "statement": view.statement,
            "source": view.source,
            "observed_at": view.observed_at.isoformat(),
            "quality": view.quality,
            "evidence_type": view.evidence_type,
        }
        for view in views
    ]


def evidence_views(state: MacroState) -> list[EvidenceView]:
    return [
        EvidenceView(
            alias=item["alias"],
            statement=item["statement"],
            source=item["source"],
            observed_at=datetime.fromisoformat(item["observed_at"]),
            quality=item["quality"],
            evidence_type=item.get("evidence_type", "news"),
        )
        for item in state.get("evidence", [])
    ]
