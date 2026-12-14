"""Agent-run recording (a DB repository, or an in-memory fake in tests)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentRun


@dataclass(frozen=True)
class AgentRunEntry:
    run_id: UUID
    agent_key: str
    prompt_version: str
    status: str
    provider: str | None = None
    model: str | None = None
    route_index: int | None = None
    fallback_reason: str | None = None
    probe_mode: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int | None = None
    error: str | None = None


class AgentRunRecorder(Protocol):
    async def record(self, entry: AgentRunEntry) -> None: ...


class AgentRunRepository:
    """Persists one row per agent call. run_id gets its FK to analysis_runs in M5."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(self, entry: AgentRunEntry) -> None:
        self.session.add(
            AgentRun(
                run_id=entry.run_id,
                agent_key=entry.agent_key,
                provider=entry.provider,
                model=entry.model,
                route_index=entry.route_index,
                fallback_reason=entry.fallback_reason,
                prompt_version=entry.prompt_version,
                probe_mode=entry.probe_mode,
                prompt_tokens=entry.prompt_tokens,
                completion_tokens=entry.completion_tokens,
                latency_ms=entry.latency_ms,
                status=entry.status,
                error=entry.error,
            )
        )
        await self.session.commit()
