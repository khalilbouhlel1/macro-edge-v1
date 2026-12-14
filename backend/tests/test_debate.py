from __future__ import annotations

from app.schemas.debate import (
    ResolutionOutcome,
    Response,
    open_challenges,
    resolution_state,
)


def response(outcome: ResolutionOutcome, *, evidence=(), limitation=None) -> Response:
    return Response(
        challenge_id="ch_1",
        outcome=outcome,
        evidence=list(evidence),
        limitation=limitation,
    )


def test_cited_evidence_resolves() -> None:
    assert (
        resolution_state(response(ResolutionOutcome.REBUTTED_WITH_EVIDENCE, evidence=["ev_001"]))
        == "resolved"
    )
    assert (
        resolution_state(response(ResolutionOutcome.ACCEPTED_AND_REVISED, evidence=["ev_002"]))
        == "resolved"
    )


def test_rebuttal_without_evidence_does_not_resolve() -> None:
    assert resolution_state(response(ResolutionOutcome.REBUTTED_WITH_EVIDENCE)) == "unresolved"


def test_limitation_resolves_only_when_documented() -> None:
    assert (
        resolution_state(
            response(ResolutionOutcome.LIMITATION_DOCUMENTED, limitation="no derivatives data")
        )
        == "resolved"
    )
    assert resolution_state(response(ResolutionOutcome.LIMITATION_DOCUMENTED)) == "unresolved"


def test_data_missing_stays_unresolved() -> None:
    assert resolution_state(response(ResolutionOutcome.DATA_MISSING)) == "unresolved"


def test_open_challenges_skip_resolved_and_low_severity() -> None:
    challenges = [
        {"challenge_id": "ch_1", "severity": "high"},
        {"challenge_id": "ch_2", "severity": "medium"},
        {"challenge_id": "ch_3", "severity": "low"},
    ]
    responses = [{"challenge_id": "ch_1", "resolution_state": "resolved"}]

    assert [challenge["challenge_id"] for challenge in open_challenges(challenges, responses)] == [
        "ch_2"
    ]
