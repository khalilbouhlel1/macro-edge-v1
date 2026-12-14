"""Capability probe: does each route's model exist, and which output mode works?

Runs on demand (``python -m app.llm.probe``), never at startup: startup must not
depend on provider availability. Results are stored in ``provider_probes`` and
consumed by the router (schema mode, disabled routes).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx2
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ModelRoutes, ProviderConfig, Settings
from app.llm.client import ChatClient
from app.llm.errors import ProviderError
from app.llm.router import route_key
from app.models import ProviderProbe

_PROBE_MESSAGES = [{"role": "user", "content": 'Reply with only this JSON: {"ok": true}'}]
_PROBE_SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}
_SCHEMA_FORMAT = {
    "type": "json_schema",
    "json_schema": {"name": "probe", "schema": _PROBE_SCHEMA},
}
_JSON_FORMAT = {"type": "json_object"}


@dataclass(frozen=True)
class ProbeResult:
    provider: str
    model: str
    models_seen: tuple[str, ...]
    schema_mode: str  # schema | json | none
    latency_ms: int | None
    model_exists: bool


async def list_models(
    http_client: httpx2.AsyncClient, provider: ProviderConfig, api_key: str
) -> list[str]:
    response = await http_client.get(
        f"{provider.base_url.rstrip('/')}/models",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    response.raise_for_status()
    return [item["id"] for item in response.json().get("data", []) if item.get("id")]


async def probe_route(
    provider_name: str,
    model: str,
    *,
    models: list[str],
    client: ChatClient,
) -> ProbeResult:
    exists = model in models
    mode = "none"
    latency_ms: int | None = None
    if exists:
        for candidate, response_format in (("schema", _SCHEMA_FORMAT), ("json", _JSON_FORMAT)):
            started = time.monotonic()
            try:
                await client.complete(
                    model=model,
                    messages=_PROBE_MESSAGES,
                    temperature=0.0,
                    response_format=response_format,
                )
            except ProviderError as error:
                if error.status_code in (400, 422):
                    continue
                break
            latency_ms = int((time.monotonic() - started) * 1000)
            mode = candidate
            break
    return ProbeResult(
        provider=provider_name,
        model=model,
        models_seen=tuple(models),
        schema_mode=mode,
        latency_ms=latency_ms,
        model_exists=exists,
    )


async def probe_routes(
    routes: ModelRoutes,
    settings: Settings,
    *,
    http_client: httpx2.AsyncClient,
    client_factory: Callable[[ProviderConfig], ChatClient],
) -> list[ProbeResult]:
    keys = settings.provider_keys()
    models_by_provider: dict[str, list[str]] = {}
    results: list[ProbeResult] = []
    for entries in routes.agents.values():
        for entry in entries:
            provider = routes.providers[entry.provider]
            if provider.key_env not in keys:
                continue
            if entry.provider not in models_by_provider:
                models_by_provider[entry.provider] = await list_models(
                    http_client, provider, keys[provider.key_env]
                )
            results.append(
                await probe_route(
                    entry.provider,
                    entry.model,
                    models=models_by_provider[entry.provider],
                    client=client_factory(provider),
                )
            )
    return results


async def store_probe_results(
    session: AsyncSession, results: list[ProbeResult], *, now: datetime | None = None
) -> None:
    checked_at = now or datetime.now(UTC)
    for result in results:
        statement = (
            pg_insert(ProviderProbe)
            .values(
                provider=result.provider,
                model=result.model,
                models_seen=list(result.models_seen),
                schema_mode=result.schema_mode,
                latency_ms=result.latency_ms,
                checked_at=checked_at,
            )
            .on_conflict_do_update(
                index_elements=["provider", "model"],
                set_={
                    "models_seen": list(result.models_seen),
                    "schema_mode": result.schema_mode,
                    "latency_ms": result.latency_ms,
                    "checked_at": checked_at,
                },
            )
        )
        await session.execute(statement)
    await session.commit()


def apply_probe_results(
    results: list[ProbeResult],
) -> tuple[dict[str, str], set[str]]:
    """Returns (modes by route key, disabled route keys)."""
    modes: dict[str, str] = {}
    disabled: set[str] = set()
    for result in results:
        key = route_key(result.provider, result.model)
        if not result.model_exists:
            disabled.add(key)
            continue
        modes[key] = result.schema_mode
        if result.schema_mode == "none":
            disabled.add(key)
    return modes, disabled


def main() -> None:  # pragma: no cover - needs real keys and network
    from app.config import load_model_routes, load_settings
    from app.db import create_engine, create_redis, create_session_factory
    from app.llm.client import OpenAICompatibleClient

    settings = load_settings()
    routes = load_model_routes(settings)
    keys = settings.provider_keys()

    async def run() -> None:
        engine = create_engine(settings.database_url)
        redis = create_redis(settings.redis_url)
        http_client = httpx2.AsyncClient(timeout=60)
        try:

            def factory(provider: ProviderConfig) -> ChatClient:
                return OpenAICompatibleClient(
                    provider.base_url,
                    keys[provider.key_env],
                    client=http_client,
                )

            results = await probe_routes(
                routes, settings, http_client=http_client, client_factory=factory
            )
            async with create_session_factory(engine)() as session:
                await store_probe_results(session, results)
            modes, disabled = apply_probe_results(results)
            for result in results:
                print(
                    f"{result.provider}/{result.model}: exists={result.model_exists} "
                    f"mode={result.schema_mode} latency={result.latency_ms}ms"
                )
            print(f"modes={len(modes)} disabled={sorted(disabled)}")
        finally:
            await http_client.aclose()
            await redis.aclose()
            await engine.dispose()

    asyncio.run(run())


if __name__ == "__main__":  # pragma: no cover
    main()
