"""Tests that need a real Postgres database (set TEST_DATABASE_URL).

Skipped locally until Docker/Postgres is available; CI runs them against a
disposable service database.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text

from app.db import create_engine, create_session_factory
from app.seed import MVP_ASSETS, seed_assets

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    return url


def run_alembic(action: str, target: str, database_url: str) -> None:
    env = {**os.environ, "DATABASE_URL": database_url}
    subprocess.run(
        [sys.executable, "-m", "alembic", action, target],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
    )


async def table_names(database_url: str) -> set[str]:
    engine = create_engine(database_url)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            return {row[0] for row in result}
    finally:
        await engine.dispose()


async def test_migrations_apply_and_roll_back(database_url: str) -> None:
    run_alembic("upgrade", "head", database_url)
    assert "assets" in await table_names(database_url)

    run_alembic("downgrade", "base", database_url)
    assert "assets" not in await table_names(database_url)

    run_alembic("upgrade", "head", database_url)
    assert "assets" in await table_names(database_url)


async def test_seed_is_idempotent(database_url: str) -> None:
    run_alembic("upgrade", "head", database_url)
    engine = create_engine(database_url)
    try:
        async with create_session_factory(engine)() as session:
            first = await seed_assets(session)
            second = await seed_assets(session)
            symbols = sorted((await session.execute(text("SELECT symbol FROM assets"))).scalars())
    finally:
        await engine.dispose()

    assert first == len(MVP_ASSETS)
    assert second == 0
    assert symbols == sorted(asset.symbol for asset in MVP_ASSETS)
