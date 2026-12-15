"""Append-only output tables: the application role cannot UPDATE or DELETE."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import AsyncEngine, create_engine, create_session_factory
from app.orchestration.persist import persist_assessments
from app.orchestration.runs import create_run
from app.outcomes import hit_rate_by_confidence, record_outcomes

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


def assessment_payload() -> dict:
    return {
        "asset": "EURUSD",
        "horizon": "short",
        "direction": "bullish",
        "confidence": "medium",
        "summary": "EURUSD is supported by the rate differential.",
        "supporting_evidence": ["ev_001"],
        "contradictory_evidence": [],
        "unresolved_disagreements": [],
        "factor_checks": [],
        "scenarios": [
            {
                "scenario_type": scenario_type,
                "confidence": "medium",
                "conditions": "conditions",
                "confirmation": "confirmation",
                "invalidation": "invalidation",
                "evidence": [{"alias": "ev_001", "relevance": "high", "relationship": "supports"}],
            }
            for scenario_type in ("bullish", "bearish", "neutral")
        ],
    }


async def attempt(engine: AsyncEngine, sql: str, params: dict | None = None) -> str:
    """Run one statement as the application role; reset the role afterwards."""
    async with engine.connect() as connection:
        try:
            await connection.execute(text("SET ROLE macro_edge_app"))
            await connection.execute(text(sql), params or {})
        except Exception:  # noqa: BLE001 - a denied statement is the expected outcome
            await connection.rollback()
            await connection.execute(text("RESET ROLE"))
            await connection.commit()
            return "denied"
        await connection.commit()
        await connection.execute(text("RESET ROLE"))
        await connection.commit()
        return "allowed"


async def test_application_role_can_only_append_and_read_outputs(
    session: AsyncSession, engine: AsyncEngine
) -> None:
    run = await create_run(
        session, assets=["EURUSD"], horizons=["short"], trigger_type=f"t_{uuid4().hex[:6]}"
    )
    ids = await persist_assessments(session, run.id, [assessment_payload()])
    assert UUID(ids[0])
    empty_ids = await persist_assessments(
        session, run.id, [{**assessment_payload(), "scenarios": []}]
    )
    assessment_id = UUID(empty_ids[0])
    scenario_id = uuid4()

    inserted = await attempt(
        engine,
        "INSERT INTO market_scenarios "
        "(id, assessment_id, scenario_type, confidence, conditions, confirmation, "
        "invalidation, evidence_aliases) VALUES "
        "(:id, :assessment_id, 'bullish', 'medium', 'c', 'cf', 'i', '[]'::jsonb)",
        {"id": scenario_id, "assessment_id": assessment_id},
    )
    selected = await attempt(engine, "SELECT count(*) FROM market_scenarios")
    updated = await attempt(engine, "UPDATE market_scenarios SET conditions = 'changed'")
    deleted = await attempt(engine, "DELETE FROM market_scenarios")

    assert inserted == "allowed"
    assert selected == "allowed"
    assert updated == "denied"
    assert deleted == "denied"


async def test_assessments_and_scenarios_are_persisted(session: AsyncSession) -> None:
    run = await create_run(
        session, assets=["EURUSD"], horizons=["short"], trigger_type=f"t_{uuid4().hex[:6]}"
    )
    ids = await persist_assessments(session, run.id, [assessment_payload()])
    scenarios = (
        (
            await session.execute(
                text("SELECT scenario_type FROM market_scenarios WHERE assessment_id = :id"),
                {"id": UUID(ids[0])},
            )
        )
        .scalars()
        .all()
    )
    assert sorted(scenarios) == ["bearish", "bullish", "neutral"]


async def test_outcomes_record_at_horizon_end_and_hit_rate(session: AsyncSession) -> None:
    from datetime import UTC, datetime, timedelta
    from decimal import Decimal

    from app.models import DataSource, MacroAssessment, MarketObservation

    now = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    start = now - timedelta(days=10)
    run = await create_run(
        session, assets=["BTCUSD"], horizons=["short"], trigger_type=f"t_{uuid4().hex[:6]}"
    )
    ids = await persist_assessments(
        session,
        run.id,
        [
            {
                **assessment_payload(),
                "asset": "BTCUSD",
                "horizon": "short",
                "direction": "bullish",
                "confidence": "medium",
                "scenarios": [],
            }
        ],
    )
    await session.execute(
        text("UPDATE macro_assessments SET created_at = :start WHERE id = :id"),
        {"start": start, "id": UUID(ids[0])},
    )
    source = DataSource(
        name=f"test_{uuid4().hex[:8]}", kind="test", base_url="https://example.test"
    )
    session.add(source)
    await session.flush()
    for days_after, price in ((0, Decimal("100")), (4, Decimal("110"))):
        session.add(
            MarketObservation(
                source_id=source.id,
                symbol="BTCUSD",
                observed_at=start + timedelta(days=days_after),
                retrieved_at=start,
                price=price,
                unit="price",
                content_hash=f"{days_after}" * 32,
                validation_status="valid",
            )
        )
    await session.commit()

    assert await record_outcomes(session, now=now) == 1
    assert await record_outcomes(session, now=now) == 0  # idempotent
    rates = await hit_rate_by_confidence(session)
    entry = next(item for item in rates if item["confidence"] == "medium")
    assert entry["total"] >= 1
    assert entry["hits"] >= 1
    assert 0 <= entry["hit_rate"] <= 1
    outcome = (
        await session.execute(
            text("SELECT realized_move FROM assessment_outcomes WHERE assessment_id = :id"),
            {"id": UUID(ids[0])},
        )
    ).scalar_one()
    assert outcome == Decimal("10.00000000")
    assert (await session.get(MacroAssessment, UUID(ids[0]))) is not None
