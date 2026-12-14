"""Append-only persistence of assessments and their scenarios, in one transaction."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MacroAssessment, MarketScenario


async def persist_assessments(
    session: AsyncSession,
    run_id: UUID,
    assessments: Sequence[Mapping[str, Any]],
    validation_errors: Sequence[Mapping[str, Any]] = (),
    *,
    supersedes: Mapping[tuple[str, str], UUID] | None = None,
) -> list[str]:
    """Insert assessments and scenarios atomically. Returns assessment ids.

    Output rows are never updated: a correction is a new row whose
    ``supersedes_id`` points at the previous one.
    """
    ids: list[str] = []
    for assessment in assessments:
        row = MacroAssessment(
            run_id=run_id,
            asset=assessment["asset"],
            horizon=str(assessment["horizon"]),
            direction=str(assessment["direction"]),
            confidence=str(assessment["confidence"]),
            summary=assessment["summary"],
            supporting_evidence=list(assessment.get("supporting_evidence", [])),
            contradictory_evidence=list(assessment.get("contradictory_evidence", [])),
            unresolved_disagreements=list(assessment.get("unresolved_disagreements", [])),
            factor_checks=[
                check.model_dump(mode="json") if hasattr(check, "model_dump") else check
                for check in assessment.get("factor_checks", [])
            ],
            strategist_output=dict(assessment),
            validation_errors=list(validation_errors),
            supersedes_id=(supersedes or {}).get((assessment["asset"], str(assessment["horizon"]))),
        )
        session.add(row)
        await session.flush()
        for scenario in assessment.get("scenarios", []):
            evidence = scenario.get("evidence", [])
            session.add(
                MarketScenario(
                    assessment_id=row.id,
                    scenario_type=str(scenario["scenario_type"]),
                    confidence=str(scenario["confidence"]),
                    conditions=scenario["conditions"],
                    confirmation=scenario["confirmation"],
                    invalidation=scenario["invalidation"],
                    evidence_aliases=[
                        ref["alias"] if isinstance(ref, dict) else str(ref) for ref in evidence
                    ],
                )
            )
        ids.append(str(row.id))
    await session.commit()
    return ids
