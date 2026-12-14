"""Analysis-run API, idempotency and detail against a real Postgres."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.recorder import AgentRunEntry, AgentRunRepository
from app.config import Settings
from app.db import AsyncEngine, create_engine, create_session_factory
from app.main import create_app
from app.models import AgentFinding, AgentRun, AnalysisRun
from app.orchestration.runs import DuplicateRun, create_run, finish_run, mark_running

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


def make_settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://unused",
        redis_url="redis://unused",
        supported_assets="XAUUSD,EURUSD,BTCUSD",
        default_horizons="short,medium,long",
    )


def make_app(engine: AsyncEngine) -> tuple:
    app = create_app(make_settings())
    enqueued: list[str] = []

    def fake_enqueue(run_id: str) -> None:
        enqueued.append(run_id)

    app.state.settings = make_settings()
    app.state.enqueue_analysis = fake_enqueue
    app.state.session_factory = create_session_factory(engine)
    return app, enqueued


async def test_post_run_is_accepted_once_and_refused_while_active(
    engine: AsyncEngine,
) -> None:
    app, enqueued = make_app(engine)
    trigger = f"manual_{uuid4().hex[:6]}"
    payload = {"assets": ["EURUSD", "XAUUSD"], "horizons": ["short"], "trigger_type": trigger}
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.post("/api/v1/analysis/run", json=payload)
        second = await client.post("/api/v1/analysis/run", json=payload)
        detail = await client.get(f"/api/v1/analysis/{first.json()['analysis_id']}")
        unsupported = await client.post(
            "/api/v1/analysis/run",
            json={"assets": ["GBPUSD"], "horizons": ["short"], "trigger_type": trigger},
        )

    assert first.status_code == 202
    assert first.json()["status"] == "queued"
    assert second.status_code == 409
    assert second.json()["code"] == "RUN_ALREADY_ACTIVE"
    assert len(enqueued) == 1
    assert detail.status_code == 200
    assert detail.json()["status"] == "queued"
    assert detail.json()["assets"] == ["EURUSD", "XAUUSD"]
    assert unsupported.status_code == 422
    assert unsupported.json()["code"] == "UNSUPPORTED_ASSET"


async def test_duplicate_is_refused_only_while_active(session: AsyncSession) -> None:
    trigger = f"test_{uuid4().hex[:6]}"
    run = await create_run(session, assets=["BTCUSD"], horizons=["short"], trigger_type=trigger)
    run_id = run.id
    with pytest.raises(DuplicateRun):
        await create_run(session, assets=["BTCUSD"], horizons=["short"], trigger_type=trigger)

    await mark_running(session, run_id)
    await finish_run(session, run_id, {"status": "completed"})
    again = await create_run(session, assets=["BTCUSD"], horizons=["short"], trigger_type=trigger)
    assert again.id != run_id


async def test_run_detail_reports_agents_findings_and_degradation(
    engine: AsyncEngine, session: AsyncSession
) -> None:
    run = await create_run(
        session, assets=["EURUSD"], horizons=["short"], trigger_type=f"t_{uuid4().hex[:6]}"
    )
    await mark_running(session, run.id)
    await AgentRunRepository(session).record(
        AgentRunEntry(
            run_id=run.id,
            agent_key="forex_specialist",
            prompt_version="v1",
            status="ok",
            provider="groq",
            model="model-a",
            route_index=1,
            fallback_reason="groq/model-a: rate limited",
        )
    )
    session.add(
        AgentFinding(
            run_id=run.id,
            finding_key="forex_specialist:f_001",
            agent_key="forex_specialist",
            asset="EURUSD",
            direction="neutral",
            statement_type="fact",
            statement="EURUSD is at 1.0842.",
            importance="high",
            evidence_aliases=["ev_001"],
            verification_status="verified",
            verifier_notes=[],
        )
    )
    await finish_run(
        session,
        run.id,
        {
            "status": "completed",
            "degraded": True,
            "degraded_reasons": ["forex_specialist: rate limited"],
            "warnings": [],
            "debate_round": 1,
        },
    )

    app, _ = make_app(engine)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        detail = await client.get(f"/api/v1/analysis/{run.id}")

    body = detail.json()
    assert detail.status_code == 200
    assert body["status"] == "completed"
    assert body["degraded"] is True
    assert body["degraded_reasons"] == ["forex_specialist: rate limited"]
    assert body["completed_agents"] == ["forex_specialist"]
    assert body["findings_count"] == 1
    assert body["debate_round"] == 1


async def test_run_detail_404(session: AsyncSession, engine: AsyncEngine) -> None:
    app, _ = make_app(engine)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(f"/api/v1/analysis/{uuid4()}")
    assert response.status_code == 404
    assert response.json()["code"] == "RUN_NOT_FOUND"


async def test_agent_runs_are_linked_to_analysis_runs(session: AsyncSession) -> None:
    run = await create_run(
        session, assets=["EURUSD"], horizons=["short"], trigger_type=f"t_{uuid4().hex[:6]}"
    )
    await AgentRunRepository(session).record(
        AgentRunEntry(run_id=run.id, agent_key="economic_data", prompt_version="v1", status="ok")
    )
    count = (
        await session.execute(AgentRun.__table__.select().where(AgentRun.run_id == run.id))
    ).all()
    assert len(count) == 1
    assert (await session.get(AnalysisRun, run.id)) is not None
