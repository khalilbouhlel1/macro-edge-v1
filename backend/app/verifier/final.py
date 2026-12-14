"""The seven final-validation rules. Any failure rejects the assessment set."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.schemas.agent import Direction
from app.schemas.assessment import AssetAssessment, ScenarioType
from app.validation.caps import CapInputs, apply_caps

_PROBABILITY_WORD = re.compile(r"(?i)\b(probability|chance|likelihood|odds)\b")
_ANY_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


@dataclass(frozen=True)
class FinalContext:
    evidence_by_alias: Mapping[str, str]
    findings: Sequence[Mapping]
    unresolved_by_key: Mapping[tuple[str, str], Sequence[str]]
    cap_inputs_by_key: Mapping[tuple[str, str], CapInputs]
    assets: tuple[str, ...]
    horizons: tuple[str, ...]


@dataclass(frozen=True)
class FinalValidationError:
    rule: int
    code: str
    message: str
    key: tuple[str, str] | None = None


def _text_fields(assessment: AssetAssessment):
    yield assessment.summary
    for scenario in assessment.scenarios:
        yield scenario.conditions
        yield scenario.confirmation
        yield scenario.invalidation


def validate_final(
    assessments: Sequence[AssetAssessment], context: FinalContext
) -> list[FinalValidationError]:
    errors: list[FinalValidationError] = []
    by_key = {(assessment.asset, str(assessment.horizon)): assessment for assessment in assessments}

    # Rule 4 is run-wide: every stored fact finding cites evidence and passed the verifier.
    for finding in context.findings:
        if finding.get("statement_type") == "fact" and (
            not finding.get("evidence") or finding.get("verification_status") != "verified"
        ):
            errors.append(
                FinalValidationError(
                    4,
                    "unverified_fact",
                    f"Fact finding {finding.get('finding_id')} is not verified",
                )
            )

    for asset in context.assets:
        for horizon in context.horizons:
            key = (asset, horizon)
            assessment = by_key.get(key)
            if assessment is None:
                errors.append(
                    FinalValidationError(
                        3, "missing_assessment", f"No assessment for {asset} {horizon}", key
                    )
                )
                continue

            # 1: every alias maps to stored evidence.
            aliases = [
                *assessment.supporting_evidence,
                *assessment.contradictory_evidence,
                *(
                    reference.alias
                    for scenario in assessment.scenarios
                    for reference in scenario.evidence
                ),
            ]
            for alias in aliases:
                if alias not in context.evidence_by_alias:
                    errors.append(
                        FinalValidationError(
                            1,
                            "unknown_alias",
                            f"{asset} {horizon} cites unknown alias '{alias}'",
                            key,
                        )
                    )

            # 2: every scenario cites evidence unless the asset is insufficient_data.
            if assessment.direction is not Direction.INSUFFICIENT_DATA:
                for scenario in assessment.scenarios:
                    if not scenario.evidence:
                        errors.append(
                            FinalValidationError(
                                2,
                                "scenario_without_evidence",
                                f"{asset} {horizon} {scenario.scenario_type} "
                                "scenario cites no evidence",
                                key,
                            )
                        )

            # 3: exactly one bullish, bearish and neutral scenario.
            types = [scenario.scenario_type for scenario in assessment.scenarios]
            if len(types) != 3 or set(types) != set(ScenarioType):
                errors.append(
                    FinalValidationError(
                        3,
                        "scenario_count",
                        f"{asset} {horizon} needs exactly one bullish, bearish and neutral "
                        f"scenario (got {[str(item) for item in types]})",
                        key,
                    )
                )

            # 5: no numeric probability in any text field.
            for text_field in _text_fields(assessment):
                if _PROBABILITY_WORD.search(text_field) and _ANY_NUMBER.search(text_field):
                    errors.append(
                        FinalValidationError(
                            5,
                            "numeric_probability",
                            f"{asset} {horizon} contains a numeric probability: "
                            f"'{text_field[:80]}'",
                            key,
                        )
                    )

            # 6: unresolved disagreements appear unchanged.
            expected = sorted(context.unresolved_by_key.get(key, ()))
            if expected and sorted(assessment.unresolved_disagreements) != expected:
                errors.append(
                    FinalValidationError(
                        6,
                        "unresolved_changed",
                        f"{asset} {horizon} unresolved disagreements changed: "
                        f"expected {expected}, got {sorted(assessment.unresolved_disagreements)}",
                        key,
                    )
                )

            # 7: confidence within caps.
            caps = apply_caps(
                assessment.confidence, context.cap_inputs_by_key.get(key, CapInputs())
            )
            if caps.confidence != assessment.confidence:
                errors.append(
                    FinalValidationError(
                        7,
                        "confidence_over_cap",
                        f"{asset} {horizon} confidence {assessment.confidence} exceeds "
                        f"cap {caps.confidence} ({'; '.join(caps.applied)})",
                        key,
                    )
                )
    return errors
