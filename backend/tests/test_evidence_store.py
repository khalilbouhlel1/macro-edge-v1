"""Evidence storage, features and the evidence API against a real Postgres."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.data.retention import prune_raw_payloads
from app.db import AsyncEngine, create_engine, create_session_factory, get_session
from app.evidence.extraction import extract_evidence
from app.features.build import build_feature_evidence
from app.main import create_app
from app.models import (
    AssetFactor,
    DataSource,
    EconomicObservation,
    EvidenceItem,
    NewsArticle,
    RawDataEvent,
    SeriesCatalog,
)
from app.seed import ASSET_FACTORS, seed_asset_factors, seed_assets

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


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


async def make_source(session: AsyncSession) -> DataSource:
    source = DataSource(
        name=f"test_{uuid4().hex[:8]}", kind="test", base_url="https://example.test"
    )
    session.add(source)
    await session.commit()
    return source


async def cleanup(session: AsyncSession, source: DataSource) -> None:
    await session.execute(delete(EvidenceItem).where(EvidenceItem.source_id == source.id))
    await session.execute(
        delete(EconomicObservation).where(EconomicObservation.source_id == source.id)
    )
    await session.execute(delete(NewsArticle).where(NewsArticle.source_id == source.id))
    await session.execute(delete(SeriesCatalog).where(SeriesCatalog.source_id == source.id))
    await session.execute(delete(DataSource).where(DataSource.id == source.id))
    await session.commit()


async def test_extraction_stores_evidence_with_provenance_and_dedupe(
    session: AsyncSession,
) -> None:
    source = await make_source(session)
    try:
        session.add(
            NewsArticle(
                source_id=source.id,
                title="Fed holds rates",
                url="https://example.test/story",
                published_at=NOW - timedelta(hours=1),
                observed_at=NOW,
                retrieved_at=NOW,
                validation_status="stale",
                content_hash="a" * 64,
            )
        )
        await session.commit()

        first = await extract_evidence(session)
        second = await extract_evidence(session)

        assert first.stored >= 1
        assert second.stored == 0
        assert second.duplicates >= first.stored
        row = (
            await session.scalars(select(EvidenceItem).where(EvidenceItem.source_id == source.id))
        ).one()
        assert row.statement == "Fed holds rates"
        assert row.source_url == "https://example.test/story"
        assert row.quality == "stale"
        assert row.observed_at == NOW
        assert row.retrieved_at == NOW
        assert row.verification_status == "unverified"
    finally:
        await cleanup(session, source)


async def test_features_are_stored_as_evidence(session: AsyncSession) -> None:
    source = await make_source(session)
    series = SeriesCatalog(
        source_id=source.id,
        series_key=f"TEST_{uuid4().hex[:6]}",
        name="test series",
        unit="percent",
        frequency="daily",
        max_age_hours=48,
    )
    session.add(series)
    await session.flush()
    try:
        for days_ago, value in ((3, Decimal("1")), (2, Decimal("3")), (1, Decimal("5"))):
            session.add(
                EconomicObservation(
                    source_id=source.id,
                    series_id=series.id,
                    period_at=NOW - timedelta(days=days_ago),
                    retrieved_at=NOW,
                    value=value,
                    unit="percent",
                    content_hash=f"{value}{'0' * 40}",
                    validation_status="valid",
                )
            )
        await session.commit()

        stored, duplicates = await build_feature_evidence(session)
        again_stored, _ = await build_feature_evidence(session)

        assert stored >= 1
        assert again_stored == 0
        features = (
            await session.scalars(
                select(EvidenceItem).where(
                    EvidenceItem.series_id == series.id,
                    EvidenceItem.evidence_type == "feature",
                )
            )
        ).all()
        keys = {feature.feature_key for feature in features}
        assert "change_vs_previous" in keys
        assert "z_score_20" in keys
        change = next(f for f in features if f.feature_key == "change_vs_previous")
        assert "change vs previous" in change.statement
        assert change.statement.endswith("= 2.00000000")
    finally:
        await cleanup(session, source)


async def test_evidence_endpoint_returns_item_and_404(session: AsyncSession) -> None:
    source = await make_source(session)
    evidence = EvidenceItem(
        source_id=source.id,
        evidence_type="news",
        statement="Fed holds rates",
        source_url="https://example.test/story",
        observed_at=NOW,
        retrieved_at=NOW,
        quality="stale",
        content_hash="b" * 64,
    )
    session.add(evidence)
    await session.commit()
    try:
        app = create_app(
            Settings(
                _env_file=None,
                database_url="postgresql+asyncpg://unused",
                redis_url="redis://unused",
            )
        )

        async def override_session():
            yield session

        app.dependency_overrides[get_session] = override_session
        transport = httpx2.ASGITransport(app=app)
        async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/evidence/{evidence.id}")
            missing = await client.get(f"/api/v1/evidence/{uuid4()}")

        assert response.status_code == 200
        body = response.json()
        assert body["statement"] == "Fed holds rates"
        assert body["source"] == source.name
        assert body["source_url"] == "https://example.test/story"
        assert body["quality"] == "stale"
        assert body["verification_status"] == "unverified"

        assert missing.status_code == 404
        assert missing.json()["code"] == "EVIDENCE_NOT_FOUND"
    finally:
        await cleanup(session, source)


async def test_asset_factor_seed_is_idempotent(session: AsyncSession) -> None:
    await seed_assets(session)
    await seed_asset_factors(session)
    assert await seed_asset_factors(session) == 0
    count = (await session.execute(select(func.count()).select_from(AssetFactor))).scalar_one()
    assert count >= len(ASSET_FACTORS)


async def test_retention_prunes_payloads_but_keeps_rows(session: AsyncSession) -> None:
    source = await make_source(session)
    old = RawDataEvent(
        source_id=source.id,
        content_hash="e" * 64,
        retrieved_at=NOW - timedelta(days=100),
        observed_at=NOW - timedelta(days=100),
        payload={"raw": "old"},
        validation_status="valid",
    )
    recent = RawDataEvent(
        source_id=source.id,
        content_hash="f" * 64,
        retrieved_at=NOW,
        observed_at=NOW,
        payload={"raw": "new"},
        validation_status="valid",
    )
    session.add_all([old, recent])
    await session.commit()
    try:
        pruned = await prune_raw_payloads(session, cutoff=NOW - timedelta(days=90))
        assert pruned >= 1
        await session.refresh(old)
        await session.refresh(recent)
        assert old.payload == {"pruned": True}
        assert recent.payload == {"raw": "new"}
    finally:
        await session.execute(delete(RawDataEvent).where(RawDataEvent.source_id == source.id))
        await session.commit()
        await cleanup(session, source)
