from __future__ import annotations

from app.schemas.agent import (
    AgentFinding,
    AgentOutput,
    EvidenceReference,
    FactorCheck,
    StatementType,
)
from app.verifier import verify_report

EVIDENCE = {
    "ev_001": "CPI change -1.2 percent",
    "ev_002": "10-year yield 4.251 percent",
}


def reference(alias: str) -> EvidenceReference:
    return EvidenceReference(alias=alias, relevance="high", relationship="supports")


def finding(**overrides) -> AgentFinding:
    values = {
        "finding_id": "f_001",
        "direction": "neutral",
        "statement_type": StatementType.FACT,
        "statement": "CPI change was -1.2 percent.",
        "importance": "high",
        "evidence": [reference("ev_001")],
    }
    values.update(overrides)
    return AgentFinding(**values)


def report(findings=(), factor_checks=()) -> AgentOutput:
    return AgentOutput(
        data_freshness="fresh",
        summary="summary",
        findings=list(findings),
        factor_checks=list(factor_checks),
        missing_data=[],
        warnings=[],
    )


def test_clean_report_has_no_issues() -> None:
    output = report(findings=[finding()])
    assert verify_report(output, evidence_by_alias=EVIDENCE) == []


def test_unknown_alias_is_rejected() -> None:
    issues = verify_report(
        report(findings=[finding(evidence=[reference("ev_999")])]),
        evidence_by_alias=EVIDENCE,
    )
    assert "unknown_alias" in [issue.code for issue in issues]
    assert issues[0].finding_id == "f_001"


def test_invented_number_is_rejected() -> None:
    output = report(findings=[finding(statement="CPI change was -2.5 percent.")])
    issues = verify_report(output, evidence_by_alias=EVIDENCE)
    assert [issue.code for issue in issues] == ["invented_number"]


def test_rounded_number_is_accepted() -> None:
    output = report(
        findings=[
            finding(statement="The 10-year yield is 4.25 percent.", evidence=[reference("ev_002")])
        ]
    )
    assert verify_report(output, evidence_by_alias=EVIDENCE) == []


def test_direction_contradicting_the_cited_sign_is_rejected() -> None:
    output = report(findings=[finding(statement="CPI increased.")])
    issues = verify_report(output, evidence_by_alias=EVIDENCE)
    assert [issue.code for issue in issues] == ["direction_conflict"]


def test_direction_consistent_with_the_cited_sign() -> None:
    output = report(findings=[finding(statement="CPI decreased.")])
    assert verify_report(output, evidence_by_alias=EVIDENCE) == []


def test_fact_without_evidence_is_rejected() -> None:
    output = report(findings=[finding(evidence=[])])
    issues = verify_report(output, evidence_by_alias=EVIDENCE)
    assert "fact_without_evidence" in [issue.code for issue in issues]


def test_missing_and_critical_factors_are_flagged() -> None:
    output = report(
        findings=[finding()],
        factor_checks=[FactorCheck(factor="real_yields", status="neutral")],
    )
    issues = verify_report(
        output,
        evidence_by_alias=EVIDENCE,
        required_factors=["usd", "real_yields", "growth"],
        critical_factors=["usd"],
    )
    assert {issue.code for issue in issues} == {"missing_factor", "missing_critical_factor"}
