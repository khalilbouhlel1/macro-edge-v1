"""Ingestion pipeline against a real Postgres (set TEST_DATABASE_URL)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.data.ingest import DATA_UNAVAILABLE, SeriesEntry, ingest_source
from app.data.providers.base import InvalidRecord, Provider, ProviderUnavailable
from app.data.quality import SeriesMeta
from app.data.rate_limit import RateLimiter
from app.data.records import EconomicObservationRecord, Record
from app.db import AsyncEngine, create_engine, create_session_factory
from app.models import DataSource, EconomicObservation, RawDataEvent, SeriesCatalog

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[1]


class FakeProvider(Provider):
    name = "fake"
    kind = "test"

    def __init__(self, items: list[dict], error: Exception | None = None) -> None:
        self.items = items
        self.error = error

    async def fetch(self) -> list[dict]:
        if self.error is not None:
            raise self.error
        return self.items

    def normalize(self, raw: dict) -> Record:
        if raw.get("invalid"):
            raise InvalidRecord("invalid item")
        return EconomicObservationRecord(
            series_key="TEST_SERIES",
            period_at=raw["period"],
            value=raw["value"],
            unit=raw.get("unit"),
        )


@dataclass
class Env:
    session: AsyncSession
    source: DataSource
    series: SeriesCatalog
    catalog: dict[str, SeriesEntry]


@pytest.fixture
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    return url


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
async def env(engine: AsyncEngine) -> AsyncIterator[Env]:
    factory: async_sessionmaker[AsyncSession] = create_session_factory(engine)
    async with factory() as session:
        source = DataSource(
            name=f"test_{uuid.uuid4().hex[:8]}", kind="test", base_url="http://test"
        )
        session.add(source)
        await session.flush()
        series = SeriesCatalog(
            source_id=source.id,
            series_key="TEST_SERIES",
            name="test series",
            unit="percent",
            frequency="daily",
            max_age_hours=48,
        )
        session.add(series)
        await session.commit()
        catalog = {
            "TEST_SERIES": SeriesEntry(
                id=series.id,
                meta=SeriesMeta(
                    series_key="TEST_SERIES",
                    unit="percent",
                    currency=None,
                    max_age_hours=48,
                ),
            )
        }
        yield Env(session=session, source=source, series=series, catalog=catalog)
        await session.execute(
            delete(EconomicObservation).where(EconomicObservation.source_id == source.id)
        )
        await session.execute(
            delete(RawDataEvent).where(RawDataEvent.source_id == source.id)
        )
        await session.execute(delete(SeriesCatalog).where(SeriesCatalog.id == series.id))
        await session.execute(delete(DataSource).where(DataSource.id == source.id))
        await session.commit()


async def count_rows(session: AsyncSession, model, source_id: uuid.UUID) -> int:
    statement = select(func.count()).select_from(model).where(model.source_id == source_id)
    return (await session.execute(statement)).scalar_one()


async def test_duplicates_are_stored_once(env: Env) -> None:
    now = datetime.now(UTC)
    items = [
        {"period": now - timedelta(hours=1), "value": Decimal("4.5")},
        {"period": now - timedelta(hours=2), "value": Decimal("4.4")},
    ]
    provider = FakeProvider(items)
    limiter = RateLimiter(None)

    first = await ingest_source(provider, env.session, env.source, env.catalog, limiter)
    second = await ingest_source(provider, env.session, env.source, env.catalog, limiter)

    assert first.stored == 2
    assert second.stored == 0
    assert second.duplicates == 2
    assert await count_rows(env.session, EconomicObservation, env.source.id) == 2
    assert await count_rows(env.session, RawDataEvent, env.source.id) == 2


async def test_rejected_records_never_reach_tables(env: Env) -> None:
    now = datetime.now(UTC)
    provider = FakeProvider(
        [
            {"period": now, "value": Decimal("1"), "unit": "USD"},
            {"period": now, "value": Decimal("1"), "invalid": True},
        ]
    )

    result = await ingest_source(
        provider, env.session, env.source, env.catalog, RateLimiter(None)
    )

    assert result.rejected == 2
    assert await count_rows(env.session, EconomicObservation, env.source.id) == 0
    assert await count_rows(env.session, RawDataEvent, env.source.id) == 0


async def test_provider_failure_is_visible_and_unavailable(env: Env) -> None:
    provider = FakeProvider([], error=ProviderUnavailable("boom"))

    result = await ingest_source(
        provider, env.session, env.source, env.catalog, RateLimiter(None)
    )

    assert result.status == DATA_UNAVAILABLE
    await env.session.refresh(env.source)
    assert env.source.status == "error"
    assert env.source.status_reason == "boom"


async def test_stale_records_are_kept_and_labeled(env: Env) -> None:
    now = datetime.now(UTC)
    provider = FakeProvider([{"period": now - timedelta(hours=100), "value": Decimal("4.5")}])

    result = await ingest_source(
        provider, env.session, env.source, env.catalog, RateLimiter(None)
    )

    assert result.stored == 1
    assert result.labeled == {"stale": 1}
    status = (
        await env.session.scalars(
            select(EconomicObservation.validation_status).where(
                EconomicObservation.source_id == env.source.id
            )
        )
    ).one()
    assert status == "stale"
