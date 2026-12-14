"""Replay recorded model outputs and capture agent-run records in tests."""

from __future__ import annotations

from app.agents.recorder import AgentRunEntry
from app.config import ModelRoutes, ProviderConfig, RouteEntry, Settings
from app.llm.client import Completion


class FakeChatClient:
    def __init__(
        self,
        responses: list[str | Exception],
        *,
        prompt_tokens: int = 10,
        completion_tokens: int = 5,
    ) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        response_format: dict[str, object] | None = None,
    ) -> Completion:
        self.calls.append(
            {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "response_format": response_format,
            }
        )
        if not self.responses:
            raise AssertionError("FakeChatClient has no response left")
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return Completion(
            text=item,
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            latency_ms=5,
        )


class InMemoryRecorder:
    def __init__(self) -> None:
        self.entries: list[AgentRunEntry] = []

    async def record(self, entry: AgentRunEntry) -> None:
        self.entries.append(entry)


def make_settings(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "database_url": "postgresql+asyncpg://u:p@localhost/db",
        "redis_url": "redis://localhost:6379/0",
    }
    values.update(overrides)
    return Settings(**values)


def make_routes(
    agents: dict[str, list[tuple[str, str]]],
    providers: dict[str, tuple[str, str]] | None = None,
) -> ModelRoutes:
    provider_configs = {
        name: ProviderConfig(name=name, base_url=base_url, key_env=key_env, limits={}, raw={})
        for name, (base_url, key_env) in (
            providers or {"groq": ("https://groq.test/v1", "GROQ_API_KEY")}
        ).items()
    }
    return ModelRoutes(
        providers=provider_configs,
        agents={
            agent: tuple(RouteEntry(provider, model) for provider, model in entries)
            for agent, entries in agents.items()
        },
    )
