from __future__ import annotations

from app.schemas.agent import EvidenceReference
from app.schemas.assessment import AssetAssessment, MarketScenario, ScenarioType
from app.validation.caps import CapInputs
from app.verifier.final import FinalContext, validate_final


def reference(alias: str = "ev_001") -> EvidenceReference:
    return EvidenceReference(alias=alias, relevance="high", relationship="supports")


def scenario(scenario_type: ScenarioType, *, evidence: bool = True) -> MarketScenario:
    return MarketScenario(
        scenario_type=scenario_type,
        confidence="medium",
        conditions="conditions",
        confirmation="confirmation",
        invalidation="invalidation",
        evidence=[reference()] if evidence else [],
    )


def assessment(**overrides) -> AssetAssessment:
    values = {
        "asset": "EURUSD",
        "horizon": "short",
        "direction": "bullish",
        "confidence": "medium",
        "summary": "EURUSD is supported by the rate differential.",
        "supporting_evidence": ["ev_001"],
        "contradictory_evidence": [],
        "unresolved_disagreements": [],
        "factor_checks": [],
        "scenarios": [
            scenario(ScenarioType.BULLISH),
            scenario(ScenarioType.BEARISH),
            scenario(ScenarioType.NEUTRAL),
        ],
    }
    values.update(overrides)
    return AssetAssessment(**values)


def context(**overrides) -> FinalContext:
    values: dict = {
        "evidence_by_alias": {"ev_001": "EURUSD reference rate 1.0842"},
        "findings": [],
        "unresolved_by_key": {},
        "cap_inputs_by_key": {("EURUSD", "short"): CapInputs()},
        "assets": ("EURUSD",),
        "horizons": ("short",),
    }
    values.update(overrides)
    return FinalContext(**values)


def test_valid_assessment_passes_all_rules() -> None:
    assert validate_final([assessment()], context()) == []


def test_rule_1_unknown_alias_is_rejected() -> None:
    errors = validate_final([assessment(supporting_evidence=["ev_999"])], context())
    assert [error.rule for error in errors] == [1]
    assert errors[0].code == "unknown_alias"


def test_rule_2_scenario_without_evidence_is_rejected() -> None:
    output = assessment(
        scenarios=[
            scenario(ScenarioType.BULLISH, evidence=False),
            scenario(ScenarioType.BEARISH),
            scenario(ScenarioType.NEUTRAL),
        ]
    )
    errors = validate_final([output], context())
    assert [error.rule for error in errors] == [2]


def test_rule_2_allows_missing_evidence_for_insufficient_data() -> None:
    output = assessment(
        direction="insufficient_data",
        confidence="insufficient_data",
        scenarios=[],
    )
    errors = validate_final([output], context())
    assert 2 not in {error.rule for error in errors}


def test_rule_3_needs_three_distinct_scenarios() -> None:
    output = assessment(scenarios=[scenario(ScenarioType.BULLISH), scenario(ScenarioType.BULLISH)])
    errors = validate_final([output], context())
    assert [error.rule for error in errors] == [3]


def test_rule_3_missing_assessment_is_rejected() -> None:
    errors = validate_final([], context())
    assert [error.rule for error in errors] == [3]


def test_rule_4_unverified_fact_is_rejected() -> None:
    findings = [
        {
            "finding_id": "forex_specialist:f_001",
            "statement_type": "fact",
            "evidence": ["ev_001"],
            "verification_status": "rejected",
        }
    ]
    errors = validate_final([assessment()], context(findings=findings))
    assert [error.rule for error in errors] == [4]


def test_rule_5_numeric_probability_is_rejected() -> None:
    output = assessment(summary="There is a 60% chance of a rally.")
    errors = validate_final([output], context())
    assert [error.rule for error in errors] == [5]


def test_rule_6_unresolved_disagreements_must_appear_unchanged() -> None:
    errors = validate_final(
        [assessment()], context(unresolved_by_key={("EURUSD", "short"): ["r1_ch_1"]})
    )
    assert [error.rule for error in errors] == [6]


def test_rule_7_confidence_over_cap_is_rejected() -> None:
    errors = validate_final(
        [assessment(confidence="high")],
        context(cap_inputs_by_key={("EURUSD", "short"): CapInputs(run_degraded=True)}),
    )
    assert [error.rule for error in errors] == [7]
    assert errors[0].code == "confidence_over_cap"
