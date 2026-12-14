"""Dependencies injected into the graph nodes.

Everything external (evidence store, feature builder, database persistence)
is a callable so the graph can be tested end to end without a database.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field

from app.agents.context import EvidenceView
from app.agents.recorder import AgentRunEntry, AgentRunRecorder
from app.config import Settings
from app.llm.router import Router


async def _no_persist(findings: list[dict]) -> list[dict]:
    return findings


async def _no_debate(round_number: int, challenges: list[dict], responses: list[dict]) -> None:
    return None


class TrackingRecorder:
    """Forwards agent-run entries and collects fallback reasons for the degraded flag."""

    def __init__(
        self, inner: AgentRunRecorder | None = None, reasons: list[str] | None = None
    ) -> None:
        self.inner = inner
        self.reasons = reasons if reasons is not None else []

    async def record(self, entry: AgentRunEntry) -> None:
        if entry.fallback_reason:
            self.reasons.append(f"{entry.agent_key}: {entry.fallback_reason}")
        if self.inner is not None:
            await self.inner.record(entry)


@dataclass
class GraphDeps:
    router: Router
    settings: Settings
    evidence_loader: Callable[[], Awaitable[list[EvidenceView]]]
    feature_builder: Callable[[], Awaitable[int]] | None = None
    findings_persister: Callable[[list[dict]], Awaitable[list[dict]]] = _no_persist
    debate_persister: Callable[[int, list[dict], list[dict]], Awaitable[None]] = _no_debate
    assessment_persister: Callable[[str, list[dict], list[dict]], Awaitable[list[str]]] | None = (
        None
    )
    recorder: AgentRunRecorder | None = None
    factors_by_asset: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    critical_by_asset: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    degraded_reasons: list[str] = field(default_factory=list)
