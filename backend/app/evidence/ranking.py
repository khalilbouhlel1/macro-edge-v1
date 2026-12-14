"""Deterministic evidence ranking and the prompt cap.

Ranking happens in code, never in a model. At most EVIDENCE_PROMPT_LIMIT items
ever reach an agent prompt.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

EVIDENCE_PROMPT_LIMIT = 20

_QUALITY_PRIORITY = {"valid": 0, "stale": 1, "suspect": 2, "incomplete": 3}
_TYPE_PRIORITY = {
    "economic_event": 0,
    "feature": 1,
    "economic_observation": 2,
    "market_observation": 3,
    "news": 4,
}
_EPOCH = datetime.min.replace(tzinfo=None)


def _sort_key(item) -> tuple[int, int, float]:  # type: ignore[no-untyped-def]
    observed: datetime | None = item.observed_at
    observed_naive = observed.replace(tzinfo=None) if observed is not None else _EPOCH
    return (
        _QUALITY_PRIORITY.get(item.quality, 9),
        _TYPE_PRIORITY.get(item.evidence_type, 9),
        -observed_naive.timestamp(),
    )


def rank_evidence(items: Sequence, *, limit: int = EVIDENCE_PROMPT_LIMIT) -> list:
    """Order evidence deterministically and cap it at the prompt limit."""
    effective_limit = max(0, min(limit, EVIDENCE_PROMPT_LIMIT))
    return sorted(items, key=_sort_key)[:effective_limit]
