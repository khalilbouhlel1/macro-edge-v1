from __future__ import annotations

from app.schemas.agent import Confidence
from app.validation.caps import CapInputs, apply_caps


def test_no_cap_keeps_high() -> None:
    assert apply_caps(Confidence.HIGH, CapInputs()).confidence is Confidence.HIGH


def test_critical_data_missing_or_stale_caps_at_low() -> None:
    result = apply_caps(Confidence.HIGH, CapInputs(critical_data_missing_or_stale=True))
    assert result.confidence is Confidence.LOW
    assert "critical series or factor" in result.applied[0]


def test_more_than_half_of_critical_factors_missing_caps_at_insufficient() -> None:
    result = apply_caps(
        Confidence.HIGH, CapInputs(missing_critical_factors=2, critical_factor_count=3)
    )
    assert result.confidence is Confidence.INSUFFICIENT_DATA


def test_half_of_critical_factors_missing_does_not_cap() -> None:
    result = apply_caps(
        Confidence.HIGH, CapInputs(missing_critical_factors=1, critical_factor_count=2)
    )
    assert result.confidence is Confidence.HIGH


def test_degraded_run_caps_at_medium() -> None:
    assert apply_caps(Confidence.HIGH, CapInputs(run_degraded=True)).confidence is Confidence.MEDIUM


def test_open_high_challenge_caps_at_medium() -> None:
    assert (
        apply_caps(Confidence.HIGH, CapInputs(open_high_challenge=True)).confidence
        is Confidence.MEDIUM
    )


def test_single_source_claim_caps_at_medium() -> None:
    assert (
        apply_caps(Confidence.HIGH, CapInputs(single_source_claim=True)).confidence
        is Confidence.MEDIUM
    )


def test_sample_disagreement_caps_at_medium() -> None:
    result = apply_caps(Confidence.HIGH, CapInputs(samples_disagree=True))
    assert result.confidence is Confidence.MEDIUM
    assert "samples disagree" in result.applied[0]


def test_fewer_than_two_independent_sources_caps_at_medium() -> None:
    result = apply_caps(Confidence.HIGH, CapInputs(independent_sources=1))
    assert result.confidence is Confidence.MEDIUM


def test_caps_never_raise_confidence() -> None:
    assert apply_caps(Confidence.LOW, CapInputs(run_degraded=True)).confidence is Confidence.LOW
