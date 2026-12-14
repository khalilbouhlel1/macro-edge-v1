"""Confidence caps, applied in code after the strategist (docs/spec/contracts.md)."""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.agent import Confidence

_ORDER = (
    Confidence.INSUFFICIENT_DATA,
    Confidence.LOW,
    Confidence.MEDIUM,
    Confidence.HIGH,
)


@dataclass(frozen=True)
class CapInputs:
    critical_data_missing_or_stale: bool = False
    missing_critical_factors: int = 0
    critical_factor_count: int = 0
    run_degraded: bool = False
    open_high_challenge: bool = False
    single_source_claim: bool = False
    samples_disagree: bool = False
    independent_sources: int = 2


@dataclass(frozen=True)
class CapResult:
    confidence: Confidence
    applied: tuple[str, ...]


def _lowest(first: Confidence, second: Confidence) -> Confidence:
    return first if _ORDER.index(first) <= _ORDER.index(second) else second


def apply_caps(confidence: Confidence, inputs: CapInputs) -> CapResult:
    caps: list[tuple[Confidence, str]] = []
    if inputs.critical_data_missing_or_stale:
        caps.append((Confidence.LOW, "critical series or factor missing or stale"))
    if (
        inputs.critical_factor_count
        and inputs.missing_critical_factors * 2 > inputs.critical_factor_count
    ):
        caps.append((Confidence.INSUFFICIENT_DATA, "more than half of critical factors missing"))
    if inputs.run_degraded:
        caps.append((Confidence.MEDIUM, "run degraded"))
    if inputs.open_high_challenge:
        caps.append((Confidence.MEDIUM, "open high-severity challenge"))
    if inputs.single_source_claim:
        caps.append((Confidence.MEDIUM, "key claim on a single source"))
    if inputs.samples_disagree:
        caps.append((Confidence.MEDIUM, "strategist samples disagree"))
    if inputs.independent_sources < 2:
        caps.append((Confidence.MEDIUM, "fewer than two independent sources within max age"))

    final = confidence
    for cap, _ in caps:
        final = _lowest(final, cap)
    applied = tuple(reason for cap, reason in caps if _ORDER.index(cap) < _ORDER.index(confidence))
    return CapResult(confidence=final, applied=applied)
