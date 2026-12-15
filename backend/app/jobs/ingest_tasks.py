"""Celery tasks that ingest one data source."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any
from uuid import UUID

import httpx2
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import load_settings
from app.data.ingest import SeriesEntry, ingest_source
from app.data.quality import SeriesMeta
from app.data.rate_limit import RateLimiter
from app.data.registry import build_provider
from app.db import create_engine, create_session_factory
from app.jobs.celery_app import celery_app
from app.models import DataSource, SeriesCatalog


async def _load_catalog(session: AsyncSession, source_id: UUID) -> dict[str, SeriesEntry]:
    rows = (
        await session.scalars(
            select(SeriesCatalog).where(
                SeriesCatalog.source_id == source_id, SeriesCatalog.enabled.is_(True)
            )
        )
    ).all()
    catalog: dict[str, SeriesEntry] = {}
    for row in rows:
        catalog[row.series_key] = SeriesEntry(
            id=row.id,
            meta=SeriesMeta(
                series_key=row.series_key,
                unit=row.unit,
                currency=row.currency,
                max_age_hours=row.max_age_hours,
                plausible_min=row.plausible_min,
                plausible_max=row.plausible_max,
                max_step_change=row.max_step_change,
                critical=row.critical,
            ),
        )
    return catalog


async def _ingest(source_name: str) -> dict[str, Any]:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    client = httpx2.AsyncClient(timeout=30)
    try:
        async with create_session_factory(engine)() as session:
            source = await session.scalar(select(DataSource).where(DataSource.name == source_name))
            if source is None:
                raise ValueError(f"Unknown data source '{source_name}'; run the seed command")
            catalog = await _load_catalog(session, source.id)
            provider = build_provider(source, client, settings, list(catalog))
            limiter = RateLimiter(provider.rate_limit_rpm)
            result = await ingest_source(provider, session, source, catalog, limiter)
            return asdict(result)
    finally:
        await client.aclose()
        await engine.dispose()


@celery_app.task(name="app.jobs.ingest_source")
def ingest_source_task(source_name: str) -> dict[str, Any]:
    return asyncio.run(_ingest(source_name))


@celery_app.task(name="app.jobs.prune_raw_payloads")
def prune_raw_payloads_task() -> int:
    return asyncio.run(_prune_raw_payloads())


async def _prune_raw_payloads() -> int:
    from datetime import UTC, datetime, timedelta

    from app.data.retention import prune_raw_payloads

    settings = load_settings()
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            cutoff = datetime.now(UTC) - timedelta(days=settings.raw_payload_retention_days)
            return await prune_raw_payloads(session, cutoff=cutoff)
    finally:
        await engine.dispose()
