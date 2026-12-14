"""Deterministic verification of agent output (docs/spec/contracts.md).

All checks live in code: alias existence, numbers cited, direction versus the
sign of the cited data, and factor coverage.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.schemas.agent import AgentOutput, AgentReport, SpecialistReport, StatementType

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ][\d:.+]+)?")
_UP_WORDS = (
    "rose",
    "rising",
    "increase",
    "increased",
    "higher",
    "gained",
    "gain",
    "up",
    "surged",
    "climbed",
    "jumped",
)
_DOWN_WORDS = (
    "fell",
    "falling",
    "decrease",
    "decreased",
    "lower",
    "lost",
    "loss",
    "down",
    "dropped",
    "declined",
    "slid",
)
# A statement number may differ from the cited one by rounding: 1% relative.
_ROUNDING_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class VerificationIssue:
    code: str
    message: str
    finding_id: str | None = None


def _numbers(text: str) -> list[Decimal]:
    values: list[Decimal] = []
    for match in _NUMBER.findall(_DATE.sub(" ", text)):
        try:
            values.append(Decimal(match))
        except InvalidOperation:  # pragma: no cover - regex only yields valid numbers
            continue
    return values


def _number_is_cited(number: Decimal, cited: Sequence[Decimal]) -> bool:
    for value in cited:
        if value == number:
            return True
        scale = max(abs(value), abs(number), Decimal(1))
        if abs(value - number) <= _ROUNDING_TOLERANCE * scale:
            return True
    return False


def _direction_conflict(statement: str, cited: Sequence[Decimal]) -> str | None:
    if not cited:
        return None
    lowered = statement.lower()
    says_up = any(word in lowered for word in _UP_WORDS)
    says_down = any(word in lowered for word in _DOWN_WORDS)
    if says_up and not says_down and max(cited) < 0:
        return "statement says up but every cited value is negative"
    if says_down and not says_up and min(cited) > 0:
        return "statement says down but every cited value is positive"
    return None


def verify_assessments(
    report: SpecialistReport, *, asset: str, horizons: Sequence[str]
) -> list[VerificationIssue]:
    """Every horizon for this specialist's asset, exactly once."""
    issues: list[VerificationIssue] = []
    seen: dict[str, int] = {}
    for assessment in report.assessments:
        if assessment.asset != asset:
            issues.append(
                VerificationIssue(
                    "wrong_asset",
                    f"Assessment for {assessment.asset} in the {asset} specialist",
                )
            )
        horizon = str(assessment.horizon)
        seen[horizon] = seen.get(horizon, 0) + 1
    for horizon in horizons:
        if horizon not in seen:
            issues.append(
                VerificationIssue("missing_horizon", f"No assessment for horizon '{horizon}'")
            )
    for horizon, count in seen.items():
        if count > 1:
            issues.append(
                VerificationIssue(
                    "duplicate_horizon", f"{count} assessments for horizon '{horizon}'"
                )
            )
    return issues


def verify_report(
    report: AgentOutput | AgentReport,
    *,
    evidence_by_alias: Mapping[str, str],
    required_factors: Sequence[str] = (),
    critical_factors: Sequence[str] = (),
) -> list[VerificationIssue]:
    issues: list[VerificationIssue] = []
    for finding in report.findings:
        aliases = [reference.alias for reference in finding.evidence]
        for alias in aliases:
            if alias not in evidence_by_alias:
                issues.append(
                    VerificationIssue(
                        "unknown_alias",
                        f"Finding {finding.finding_id} cites unknown alias '{alias}'",
                        finding.finding_id,
                    )
                )
        if finding.statement_type is StatementType.FACT and not aliases:
            issues.append(
                VerificationIssue(
                    "fact_without_evidence",
                    f"Fact finding {finding.finding_id} cites no evidence",
                    finding.finding_id,
                )
            )
        cited_text = " ".join(
            evidence_by_alias[alias] for alias in aliases if alias in evidence_by_alias
        )
        cited_numbers = _numbers(cited_text)
        for number in _numbers(finding.statement):
            if not _number_is_cited(number, cited_numbers):
                issues.append(
                    VerificationIssue(
                        "invented_number",
                        f"Finding {finding.finding_id} states {number}, "
                        "which is not in its cited evidence",
                        finding.finding_id,
                    )
                )
        conflict = _direction_conflict(finding.statement, cited_numbers)
        if conflict is not None:
            issues.append(
                VerificationIssue(
                    "direction_conflict",
                    f"Finding {finding.finding_id}: {conflict}",
                    finding.finding_id,
                )
            )

    checked = {check.factor for check in report.factor_checks}
    for check in report.factor_checks:
        for alias in check.evidence:
            if alias not in evidence_by_alias:
                issues.append(
                    VerificationIssue(
                        "unknown_alias",
                        f"Factor '{check.factor}' cites unknown alias '{alias}'",
                    )
                )
    for factor in required_factors:
        if factor not in checked:
            code = "missing_critical_factor" if factor in critical_factors else "missing_factor"
            issues.append(
                VerificationIssue(code, f"Factor '{factor}' is not covered by factor_checks")
            )
    return issues
