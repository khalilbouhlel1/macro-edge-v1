"""Verification status: only checked evidence becomes verified."""

from __future__ import annotations

from enum import StrEnum


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    REJECTED = "rejected"


class EvidenceVerificationError(Exception):
    """Evidence cannot be verified; the message is safe to show."""


def structural_problems(item) -> list[str]:  # type: ignore[no-untyped-def]
    """Provenance checks that must hold before an item may be verified."""
    problems: list[str] = []
    if not item.source_url:
        problems.append("missing source URL")
    if item.observed_at is None:
        problems.append("missing observation timestamp")
    if item.retrieved_at is None:
        problems.append("missing retrieval timestamp")
    if item.quality == "rejected":
        problems.append("evidence was rejected by data quality")
    return problems


def verify_evidence(item, *, passed: bool, reason: str | None = None) -> VerificationStatus:  # type: ignore[no-untyped-def]
    """Apply a verification result. A rejected item can never become verified."""
    if item.verification_status == VerificationStatus.REJECTED:
        raise EvidenceVerificationError(
            f"Evidence {item.id} was rejected and cannot be re-verified"
            + (f": {reason}" if reason else "")
        )
    problems = structural_problems(item)
    if passed and not problems:
        item.verification_status = VerificationStatus.VERIFIED
    else:
        item.verification_status = VerificationStatus.REJECTED
        if reason:
            problems.append(reason)
    return VerificationStatus(item.verification_status)
