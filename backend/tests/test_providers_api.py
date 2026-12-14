"""Agent-run persistence and the providers endpoint against a real Postgres."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.recorder import AgentRunEntry, AgentRunRepository
from app.config import Settings
from app.db import AsyncEngine, create_engine, create_session_factory
from app.llm.probe import ProbeResult, store_probe_results
from app.main import create_app
from app.models import AgentRun, AnalysisRun

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_URL": database_url},
        check=True,
    )
    engine = create_engine(database_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = create_session_factory(engine)
    async with factory() as session:
        yield session


def make_app(settings: Settings, routes, session_factory):
    app = create_app(settings)
    app.state.settings = settings
    app.state.model_routes = routes
    app.state.session_factory = session_factory
    return app


async def test_providers_endpoint_lists_routes_and_probe_results(
    session: AsyncSession, engine: AsyncEngine
) -> None:
    from tests.fakes import make_routes, make_settings

    routes = make_routes(
        {"news_intelligence": [("groq", "model-a"), ("groq", "model-b")]},
        providers={"groq": ("https://groq.test/v1", "GROQ_API_KEY")},
    )
    await store_probe_results(
        session,
        [
            ProbeResult(
                provider="groq",
                model="model-a",
                models_seen=("model-a", "model-b"),
                schema_mode="schema",
                latency_ms=42,
                model_exists=True,
            )
        ],
    )
    settings = make_settings(groq_api_key="test-key")
    app = make_app(settings, routes, create_session_factory(engine))

    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/providers")

    assert response.status_code == 200
    body = response.json()
    assert body["providers"][0]["name"] == "groq"
    assert body["providers"][0]["key_configured"] is True
    agent = body["agents"][0]
    assert agent["agent"] == "news_intelligence"
    assert [route["model"] for route in agent["routes"]] == ["model-a", "model-b"]
    assert agent["routes"][0]["probe_mode"] == "schema"
    assert agent["routes"][0]["latency_ms"] == 42
    assert agent["routes"][1]["probe_mode"] is None


async def test_agent_run_repository_persists_route_details(session: AsyncSession) -> None:
    run_id = uuid4()
    session.add(
        AnalysisRun(
            id=run_id,
            idempotency_key=f"test-{run_id}",
            trigger_type="test",
            assets=[],
            horizons=[],
        )
    )
    await session.commit()
    await AgentRunRepository(session).record(
        AgentRunEntry(
            run_id=run_id,
            agent_key="news_intelligence",
            prompt_version="v1",
            status="ok",
            provider="groq",
            model="model-a",
            route_index=1,
            fallback_reason="groq/model-a: rate limited",
            probe_mode="json",
            prompt_tokens=10,
            completion_tokens=5,
            latency_ms=7,
        )
    )

    row = (await session.scalars(select(AgentRun).where(AgentRun.run_id == run_id))).one()
    assert row.provider == "groq"
    assert row.model == "model-a"
    assert row.route_index == 1
    assert row.fallback_reason == "groq/model-a: rate limited"
    assert row.probe_mode == "json"
    assert row.prompt_tokens == 10
    assert row.latency_ms == 7
    assert row.created_at is not None and row.created_at.astimezone(UTC) <= datetime.now(UTC)
