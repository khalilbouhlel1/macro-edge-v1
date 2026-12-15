"""Celery tasks that run the analysis graph."""

from __future__ import annotations

import asyncio
from uuid import UUID

from app.jobs.celery_app import celery_app


def enqueue_analysis(run_id: str) -> None:
    run_analysis_task.delay(run_id)


@celery_app.task(name="app.jobs.run_analysis")
def run_analysis_task(run_id: str) -> dict:
    return asyncio.run(_execute(UUID(run_id)))


async def _execute(run_id: UUID) -> dict:
    from app.orchestration.job import execute_run

    return await execute_run(run_id)


@celery_app.task(name="app.jobs.record_outcomes")
def record_outcomes_task() -> int:
    return asyncio.run(_record_outcomes())


async def _record_outcomes() -> int:
    from app.config import load_settings
    from app.db import create_engine, create_session_factory
    from app.outcomes import record_outcomes

    settings = load_settings()
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            return await record_outcomes(session)
    finally:
        await engine.dispose()


@celery_app.task(name="app.jobs.schedule_full_analysis")
def schedule_full_analysis_task() -> str | None:
    return asyncio.run(_schedule())


async def _schedule() -> str | None:
    from app.config import load_settings
    from app.db import create_engine, create_session_factory
    from app.orchestration.runs import DuplicateRun, create_run

    settings = load_settings()
    assets = [item.strip() for item in settings.supported_assets.split(",") if item.strip()]
    horizons = [item.strip() for item in settings.default_horizons.split(",") if item.strip()]
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            try:
                run = await create_run(
                    session,
                    assets=assets,
                    horizons=horizons,
                    trigger_type="scheduled",
                )
            except DuplicateRun:
                return None
    finally:
        await engine.dispose()
    enqueue_analysis(str(run.id))
    return str(run.id)
