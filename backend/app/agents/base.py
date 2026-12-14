"""Base agent: prompt, router call, contract parsing and run recording."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.agents.context import AgentContext
from app.agents.recorder import AgentRunEntry, AgentRunRecorder
from app.llm.errors import LLMError
from app.llm.router import Router
from app.schemas.agent import AgentOutput, AgentReport

PROMPTS_DIR = Path(__file__).parent / "prompts"


@dataclass(frozen=True)
class AgentFailure:
    agent_key: str
    error: str
    status: str = "failed"


AgentResult = AgentReport | AgentFailure


class BaseAgent(ABC):
    key: str
    prompt_version: str
    temperature: float = 0.0

    def __init__(self, router: Router, *, recorder: AgentRunRecorder | None = None) -> None:
        self.router = router
        self.recorder = recorder

    def system_prompt(self) -> str:
        return (PROMPTS_DIR / f"{self.key}.txt").read_text(encoding="utf-8")

    @abstractmethod
    def user_message(self, context: AgentContext) -> str:
        """The task-specific user message built from ranked evidence."""

    def messages(self, context: AgentContext) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": self.system_prompt()},
            {"role": "user", "content": self.user_message(context)},
        ]

    async def run(
        self, context: AgentContext, *, run_id: UUID, now: datetime | None = None
    ) -> AgentResult:
        started = time.monotonic()
        try:
            result = await self.router.complete(
                self.key,
                self.messages(context),
                temperature=self.temperature,
                contract=AgentOutput,
            )
        except LLMError as error:
            await self._record(
                AgentRunEntry(
                    run_id=run_id,
                    agent_key=self.key,
                    prompt_version=self.prompt_version,
                    status="failed",
                    latency_ms=int((time.monotonic() - started) * 1000),
                    error=str(error),
                )
            )
            return AgentFailure(agent_key=self.key, error=str(error))

        output = result.parsed
        assert isinstance(output, AgentOutput)
        report = AgentReport(
            **output.model_dump(),
            run_id=run_id,
            agent_key=self.key,
            created_at=now or datetime.now(UTC),
            prompt_version=self.prompt_version,
        )
        await self._record(
            AgentRunEntry(
                run_id=run_id,
                agent_key=self.key,
                prompt_version=self.prompt_version,
                status="ok",
                provider=result.route.provider,
                model=result.route.model,
                route_index=result.route.route_index,
                fallback_reason=result.route.fallback_reason,
                probe_mode=result.route.probe_mode,
                prompt_tokens=result.completion.prompt_tokens,
                completion_tokens=result.completion.completion_tokens,
                latency_ms=result.completion.latency_ms,
            )
        )
        return report

    async def _record(self, entry: AgentRunEntry) -> None:
        if self.recorder is not None:
            await self.recorder.record(entry)
