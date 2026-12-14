"""Agent input context: ranked evidence with aliases plus the factor checklist."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class EvidenceView:
    alias: str
    statement: str
    source: str
    observed_at: datetime
    quality: str


@dataclass(frozen=True)
class AgentContext:
    assets: tuple[str, ...]
    horizons: tuple[str, ...]
    evidence: tuple[EvidenceView, ...] = ()
    factors: tuple[str, ...] = ()
    critical_factors: tuple[str, ...] = ()
    missing_data: tuple[str, ...] = field(default=())

    def evidence_block(self) -> str:
        blocks = []
        for item in self.evidence:
            blocks.append(
                f'<evidence alias="{item.alias}" source="{item.source}" '
                f'quality="{item.quality}" observed_at="{item.observed_at.isoformat()}">\n'
                f"{item.statement}\n</evidence>"
            )
        return "\n".join(blocks)
