"""Idempotent seed of reference data (assets)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import load_settings
from app.db import create_engine, create_session_factory
from app.models import Asset


@dataclass(frozen=True)
class SeedAsset:
    symbol: str
    name: str
    asset_class: str


MVP_ASSETS: tuple[SeedAsset, ...] = (
    SeedAsset("XAUUSD", "Gold / US Dollar", "metals"),
    SeedAsset("EURUSD", "Euro / US Dollar", "fx"),
    SeedAsset("BTCUSD", "Bitcoin / US Dollar", "crypto"),
)


async def seed_assets(session: AsyncSession) -> int:
    existing = set((await session.scalars(select(Asset.symbol))).all())
    added = 0
    for asset in MVP_ASSETS:
        if asset.symbol not in existing:
            session.add(Asset(symbol=asset.symbol, name=asset.name, asset_class=asset.asset_class))
            added += 1
    await session.commit()
    return added


async def main() -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            added = await seed_assets(session)
    finally:
        await engine.dispose()
    print(f"Seeded {added} asset(s); {len(MVP_ASSETS)} known.")


if __name__ == "__main__":
    asyncio.run(main())
