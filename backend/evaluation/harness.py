"""Evaluation harness: replay recorded point-in-time cases and gate on regressions.

Usage (from backend/):

    uv run python -m evaluation.harness                 # print metrics and gate
    uv run python -m evaluation.harness --write-baseline

A case is point-in-time: it stores the evidence available at ``as_of`` and a
recorded model output from that date, never later data. Metrics:
schema pass rate, citation validity, hallucinated-number rate, direction hit
rate. CI fails when the first three regress against ``baseline.json``.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from app.schemas.agent import AgentOutput
from app.verifier.checks import verify_report

CASES_DIR = Path(__file__).parent / "cases"
BASELINE_PATH = Path(__file__).parent / "baseline.json"


@dataclass(frozen=True)
class Metrics:
    cases: int
    schema_pass_rate: float
    citation_validity: float
    hallucinated_number_rate: float
    direction_hit_rate: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def load_cases(directory: Path = CASES_DIR) -> list[dict]:
    return [
        json.loads(path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*.json"))
    ]


def evaluate(cases: list[dict]) -> Metrics:
    schema_ok = citation_ok = findings_total = hallucinated = hits = outcomes = 0
    for case in cases:
        try:
            output = AgentOutput.model_validate(case["model_output"])
        except ValueError:
            continue
        schema_ok += 1
        evidence = case.get("evidence", {})
        issues = verify_report(output, evidence_by_alias=evidence)
        if not any(issue.code == "unknown_alias" for issue in issues):
            citation_ok += 1
        findings_total += len(output.findings)
        hallucinated += sum(1 for issue in issues if issue.code == "invented_number")
        if case.get("realized_direction") and output.findings:
            outcomes += 1
            if str(output.findings[0].direction) == case["realized_direction"]:
                hits += 1
    return Metrics(
        cases=len(cases),
        schema_pass_rate=schema_ok / len(cases) if cases else 0.0,
        citation_validity=citation_ok / schema_ok if schema_ok else 0.0,
        hallucinated_number_rate=hallucinated / findings_total if findings_total else 0.0,
        direction_hit_rate=hits / outcomes if outcomes else None,
    )


def regressions(metrics: Metrics, baseline: dict) -> list[str]:
    problems: list[str] = []
    if metrics.schema_pass_rate < baseline["schema_pass_rate"]:
        problems.append(
            f"schema pass rate {metrics.schema_pass_rate:.3f} < {baseline['schema_pass_rate']:.3f}"
        )
    if metrics.citation_validity < baseline["citation_validity"]:
        problems.append(
            f"citation validity {metrics.citation_validity:.3f} "
            f"< {baseline['citation_validity']:.3f}"
        )
    if metrics.hallucinated_number_rate > baseline["hallucinated_number_rate"]:
        problems.append(
            "hallucinated number rate "
            f"{metrics.hallucinated_number_rate:.3f} > {baseline['hallucinated_number_rate']:.3f}"
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    metrics = evaluate(load_cases())
    print(json.dumps(metrics.as_dict(), indent=2))
    if "--write-baseline" in args:
        BASELINE_PATH.write_text(json.dumps(metrics.as_dict(), indent=2), encoding="utf-8")
        print(f"Baseline written to {BASELINE_PATH}.")
        return 0
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    problems = regressions(metrics, baseline)
    if problems:
        print("REGRESSION: " + "; ".join(problems))
        return 1
    print("No regression against the baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
