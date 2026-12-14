"""One OpenAI-compatible chat client for every provider."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

import httpx2

from app.llm.errors import ModelUnavailable, ProviderError, RateLimited


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ChatClient(Protocol):
    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        response_format: dict[str, object] | None = None,
    ) -> Completion: ...


def _retry_after(response: httpx2.Response) -> float | None:
    value = response.headers.get("retry-after")
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


class OpenAICompatibleClient:
    """POST {base_url}/chat/completions with a bearer key."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        client: httpx2.AsyncClient,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.client = client
        self.timeout = timeout

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        response_format: dict[str, object] | None = None,
    ) -> Completion:
        payload: dict[str, object] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        started = time.monotonic()
        response = await self.client.post(
            f"{self.base_url}/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=self.timeout,
        )
        latency_ms = int((time.monotonic() - started) * 1000)

        if response.status_code == 429:
            raise RateLimited("provider returned 429", retry_after=_retry_after(response))
        if response.status_code in (404, 410):
            raise ModelUnavailable(
                f"model '{model}' is not available", status_code=response.status_code
            )
        if response.status_code >= 400:
            raise ProviderError(
                f"provider returned {response.status_code}", status_code=response.status_code
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("provider returned no choices")
        content = (choices[0].get("message") or {}).get("content")
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("provider returned an empty message")
        usage = data.get("usage") or {}
        return Completion(
            text=content,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            latency_ms=latency_ms,
        )
