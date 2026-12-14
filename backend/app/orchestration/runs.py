"""Analysis-run persistence and the idempotency rule."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AnalysisRun


class DuplicateRun(Exception):
    """An identical run is already queued or running."""


def build_idempotency_key(assets: list[str], horizons: list[str], trigger_type: str) -> str:
    canonical = "|".join((",".join(sorted(assets)), ",".join(sorted(horizons)), trigger_type))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def create_run(
    session: AsyncSession,
    *,
    assets: list[str],
    horizons: list[str],
    trigger_type: str,
) -> AnalysisRun:
    run = AnalysisRun(
        idempotency_key=build_idempotency_key(assets, horizons, trigger_type),
        trigger_type=trigger_type,
        assets=sorted(assets),
        horizons=list(horizons),
    )
    session.add(run)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise DuplicateRun("an identical run is already queued or running") from error
    await session.refresh(run)
    return run


async def get_run(session: AsyncSession, run_id: UUID) -> AnalysisRun | None:
    return await session.get(AnalysisRun, run_id)


async def mark_running(session: AsyncSession, run_id: UUID) -> AnalysisRun | None:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        return None
    run.status = "running"
    run.started_at = datetime.now(UTC)
    await session.commit()
    return run


async def finish_run(session: AsyncSession, run_id: UUID, state: dict) -> AnalysisRun | None:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        return None
    run.status = state.get("status", "completed")
    run.degraded = bool(state.get("degraded", False))
    run.degraded_reasons = list(state.get("degraded_reasons", []))
    run.warnings = list(state.get("warnings", []))
    run.debate_round = int(state.get("debate_round", 0))
    run.completed_at = datetime.now(UTC)
    await session.commit()
    return run


async def fail_run(session: AsyncSession, run_id: UUID, error: str) -> None:
    run = await session.get(AnalysisRun, run_id)
    if run is None:
        return
    run.status = "failed"
    run.error = error
    run.completed_at = datetime.now(UTC)
    await session.commit()
