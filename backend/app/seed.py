"""Idempotent seed of reference data: assets, data sources, series catalog."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import load_settings
from app.db import create_engine, create_session_factory
from app.models import Asset, AssetFactor, DataSource, SeriesCatalog


@dataclass(frozen=True)
class SeedAsset:
    symbol: str
    name: str
    asset_class: str


@dataclass(frozen=True)
class SeedSource:
    name: str
    kind: str
    base_url: str
    terms_url: str | None = None
    requires_key: bool = False


@dataclass(frozen=True)
class SeedSeries:
    source: str
    series_key: str
    name: str
    unit: str
    currency: str | None
    frequency: str
    max_age_hours: int
    critical: bool = True
    plausible_min: Decimal | None = None
    plausible_max: Decimal | None = None
    max_step_change: Decimal | None = None


@dataclass(frozen=True)
class SeedFactor:
    asset_symbol: str
    factor_key: str
    name: str
    critical: bool = True


ASSETS: tuple[SeedAsset, ...] = (
    SeedAsset("XAUUSD", "Gold / US Dollar", "metals"),
    SeedAsset("XAGUSD", "Silver / US Dollar", "metals"),
    SeedAsset("EURUSD", "Euro / US Dollar", "fx"),
    SeedAsset("GBPUSD", "British Pound / US Dollar", "fx"),
    SeedAsset("USDJPY", "US Dollar / Japanese Yen", "fx"),
    SeedAsset("AUDUSD", "Australian Dollar / US Dollar", "fx"),
    SeedAsset("USDCAD", "US Dollar / Canadian Dollar", "fx"),
    SeedAsset("USDCHF", "US Dollar / Swiss Franc", "fx"),
    SeedAsset("NZDUSD", "New Zealand Dollar / US Dollar", "fx"),
    SeedAsset("BTCUSD", "Bitcoin / US Dollar", "crypto"),
    SeedAsset("ETHUSD", "Ether / US Dollar", "crypto"),
    SeedAsset("SOLUSD", "Solana / US Dollar", "crypto"),
)

DATA_SOURCES: tuple[SeedSource, ...] = (
    SeedSource(
        "fred",
        "statistical_api",
        "https://api.stlouisfed.org",
        terms_url="https://fred.stlouisfed.org/legal",
        requires_key=True,
    ),
    SeedSource(
        "fred_releases",
        "calendar",
        "https://api.stlouisfed.org",
        terms_url="https://fred.stlouisfed.org/legal",
        requires_key=True,
    ),
    SeedSource(
        "ecb",
        "statistical_api",
        "https://data-api.ecb.europa.eu",
        terms_url="https://www.ecb.europa.eu/legal/copyright/html/index.en.html",
    ),
    SeedSource(
        "fed_press",
        "central_bank_feed",
        "https://www.federalreserve.gov/feeds/press_all.xml",
        terms_url="https://www.federalreserve.gov/website_policies.htm",
    ),
    SeedSource(
        "boe_news",
        "central_bank_feed",
        "https://www.bankofengland.co.uk/rss/news",
        terms_url="https://www.bankofengland.co.uk/legal",
    ),
    SeedSource(
        "boj_news",
        "central_bank_feed",
        "https://www.boj.or.jp/en/rss/whatsnew.xml",
        terms_url="https://www.boj.or.jp/en/about/term.htm",
    ),
    SeedSource(
        "coingecko",
        "market_api",
        "https://api.coingecko.com",
        terms_url="https://www.coingecko.com/en/terms",
    ),
    SeedSource(
        "binance",
        "market_api",
        "https://api.binance.com",
        terms_url="https://www.binance.com/en/terms",
    ),
    SeedSource(
        "news_rss",
        "news_rss",
        "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        terms_url="https://www.dowjones.com/terms-of-use/",
    ),
)

# Critical series for the MVP assets. Series prices for XAUUSD and EURUSD spot
# are not seeded: no free source with acceptable terms was found (see
# PROJECT_MAP.md), so price-dependent checks return DATA_UNAVAILABLE.
SERIES: tuple[SeedSeries, ...] = (
    SeedSeries(
        "fred",
        "DFII10",
        "10-year real yield (TIPS), gold and BTC macro driver",
        "percent",
        None,
        "daily",
        96,
        plausible_min=Decimal("-10"),
        plausible_max=Decimal("30"),
        max_step_change=Decimal("1"),
    ),
    SeedSeries(
        "fred",
        "DGS10",
        "10-year nominal Treasury yield, EURUSD rate differential leg",
        "percent",
        None,
        "daily",
        96,
        plausible_min=Decimal("0"),
        plausible_max=Decimal("30"),
        max_step_change=Decimal("1.5"),
    ),
    SeedSeries(
        "fred",
        "CPIAUCSL",
        "US CPI all urban consumers, inflation input",
        "index",
        None,
        "monthly",
        2160,
        plausible_min=Decimal("0"),
        plausible_max=Decimal("2000"),
        max_step_change=Decimal("50"),
    ),
    SeedSeries(
        "fred",
        "DTWEXBGS",
        "Nominal broad US dollar index, USD factor",
        "index",
        None,
        "daily",
        96,
        plausible_min=Decimal("50"),
        plausible_max=Decimal("200"),
        max_step_change=Decimal("10"),
    ),
    SeedSeries(
        "fred",
        "DFF",
        "Effective federal funds rate, policy stance",
        "percent",
        None,
        "daily",
        96,
        plausible_min=Decimal("0"),
        plausible_max=Decimal("30"),
        max_step_change=Decimal("2"),
    ),
    SeedSeries(
        "ecb",
        "EXR/D.USD.EUR.SP00.A",
        "Euro reference rate against the US dollar",
        "ratio",
        None,
        "daily",
        96,
        plausible_min=Decimal("0.5"),
        plausible_max=Decimal("2.5"),
        max_step_change=Decimal("0.1"),
    ),
    SeedSeries(
        "coingecko",
        "bitcoin",
        "Bitcoin spot price (USD), crypto factor",
        "price",
        "USD",
        "intraday",
        2,
        plausible_min=Decimal("0"),
        plausible_max=Decimal("1000000"),
        max_step_change=Decimal("20000"),
    ),
    SeedSeries(
        "binance",
        "BTCUSDT",
        "Bitcoin spot price (Binance BTC/USDT), cross-check",
        "price",
        "USD",
        "intraday",
        2,
        plausible_min=Decimal("0"),
        plausible_max=Decimal("1000000"),
        max_step_change=Decimal("20000"),
    ),
)

# Required-factors checklist per asset (docs/spec/contracts.md).
ASSET_FACTORS: tuple[SeedFactor, ...] = (
    SeedFactor("XAUUSD", "usd", "US dollar strength"),
    SeedFactor("XAUUSD", "real_yields", "Real yields"),
    SeedFactor("XAUUSD", "inflation_expectations", "Inflation expectations"),
    SeedFactor("XAUUSD", "safe_haven_flows", "Safe-haven flows"),
    SeedFactor("XAGUSD", "usd", "US dollar strength"),
    SeedFactor("XAGUSD", "real_yields", "Real yields"),
    SeedFactor("XAGUSD", "industrial_demand", "Industrial demand"),
    SeedFactor("EURUSD", "rate_differential", "US-Euro area rate differential"),
    SeedFactor("EURUSD", "ez_inflation", "Euro-area inflation"),
    SeedFactor("EURUSD", "us_inflation", "US inflation"),
    SeedFactor("EURUSD", "growth", "Relative growth"),
    SeedFactor("EURUSD", "central_bank_divergence", "ECB-Fed policy divergence"),
    SeedFactor("GBPUSD", "rate_differential", "US-UK rate differential"),
    SeedFactor("GBPUSD", "uk_inflation", "UK inflation"),
    SeedFactor("GBPUSD", "growth", "Relative growth"),
    SeedFactor("GBPUSD", "central_bank_divergence", "BoE-Fed policy divergence"),
    SeedFactor("USDJPY", "rate_differential", "US-Japan rate differential"),
    SeedFactor("USDJPY", "boj_policy", "Bank of Japan policy"),
    SeedFactor("USDJPY", "intervention_risk", "Intervention risk"),
    SeedFactor("USDJPY", "risk_sentiment", "Risk sentiment"),
    SeedFactor("AUDUSD", "rate_differential", "US-Australia rate differential"),
    SeedFactor("AUDUSD", "china_growth", "China growth"),
    SeedFactor("AUDUSD", "commodity_prices", "Commodity prices"),
    SeedFactor("USDCAD", "rate_differential", "US-Canada rate differential"),
    SeedFactor("USDCAD", "oil_prices", "Oil prices"),
    SeedFactor("USDCAD", "central_bank_divergence", "BoC-Fed policy divergence"),
    SeedFactor("USDCHF", "snb_policy", "Swiss National Bank policy"),
    SeedFactor("USDCHF", "safe_haven_flows", "Safe-haven flows"),
    SeedFactor("USDCHF", "rate_differential", "US-Switzerland rate differential"),
    SeedFactor("NZDUSD", "rate_differential", "US-New Zealand rate differential"),
    SeedFactor("NZDUSD", "rbnz_policy", "Reserve Bank of New Zealand policy"),
    SeedFactor("NZDUSD", "dairy_prices", "Dairy prices"),
    SeedFactor("BTCUSD", "liquidity", "Global liquidity"),
    SeedFactor("BTCUSD", "usd", "US dollar"),
    SeedFactor("BTCUSD", "flows", "ETF and exchange flows"),
    SeedFactor("BTCUSD", "dominance", "Bitcoin dominance"),
    SeedFactor("BTCUSD", "regulation", "Regulation"),
    SeedFactor("ETHUSD", "liquidity", "Global liquidity"),
    SeedFactor("ETHUSD", "usd", "US dollar"),
    SeedFactor("ETHUSD", "eth_btc_ratio", "ETH/BTC ratio"),
    SeedFactor("ETHUSD", "staking_flows", "Staking and ETF flows"),
    SeedFactor("SOLUSD", "liquidity", "Global liquidity"),
    SeedFactor("SOLUSD", "usd", "US dollar"),
    SeedFactor("SOLUSD", "onchain_activity", "On-chain activity"),
)


async def seed_assets(session: AsyncSession) -> int:
    existing = set((await session.scalars(select(Asset.symbol))).all())
    added = 0
    for asset in ASSETS:
        if asset.symbol not in existing:
            session.add(Asset(symbol=asset.symbol, name=asset.name, asset_class=asset.asset_class))
            added += 1
    await session.commit()
    return added


async def seed_sources(session: AsyncSession) -> int:
    existing = set((await session.scalars(select(DataSource.name))).all())
    added = 0
    for source in DATA_SOURCES:
        if source.name not in existing:
            session.add(
                DataSource(
                    name=source.name,
                    kind=source.kind,
                    base_url=source.base_url,
                    terms_url=source.terms_url,
                    requires_key=source.requires_key,
                )
            )
            added += 1
    await session.commit()
    return added


async def seed_series(session: AsyncSession) -> int:
    source_ids = dict((await session.execute(select(DataSource.name, DataSource.id))).all())
    existing = set(
        (await session.execute(select(SeriesCatalog.source_id, SeriesCatalog.series_key))).all()
    )
    added = 0
    for series in SERIES:
        source_id = source_ids.get(series.source)
        if source_id is None:
            raise RuntimeError(f"Seed source '{series.source}' is missing")
        if (source_id, series.series_key) in existing:
            continue
        session.add(
            SeriesCatalog(
                source_id=source_id,
                series_key=series.series_key,
                name=series.name,
                unit=series.unit,
                currency=series.currency,
                frequency=series.frequency,
                max_age_hours=series.max_age_hours,
                plausible_min=series.plausible_min,
                plausible_max=series.plausible_max,
                max_step_change=series.max_step_change,
                critical=series.critical,
            )
        )
        added += 1
    await session.commit()
    return added


async def seed_asset_factors(session: AsyncSession) -> int:
    asset_ids = dict((await session.execute(select(Asset.symbol, Asset.id))).all())
    existing = set(
        (await session.execute(select(AssetFactor.asset_id, AssetFactor.factor_key))).all()
    )
    added = 0
    for factor in ASSET_FACTORS:
        asset_id = asset_ids.get(factor.asset_symbol)
        if asset_id is None:
            raise RuntimeError(f"Seed asset '{factor.asset_symbol}' is missing")
        if (asset_id, factor.factor_key) in existing:
            continue
        session.add(
            AssetFactor(
                asset_id=asset_id,
                factor_key=factor.factor_key,
                name=factor.name,
                critical=factor.critical,
            )
        )
        added += 1
    await session.commit()
    return added


async def seed_reference(session: AsyncSession) -> dict[str, int]:
    return {
        "assets": await seed_assets(session),
        "sources": await seed_sources(session),
        "series": await seed_series(session),
        "factors": await seed_asset_factors(session),
    }


async def main() -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    try:
        async with create_session_factory(engine)() as session:
            counts = await seed_reference(session)
    finally:
        await engine.dispose()
    summary = ", ".join(f"{name} +{count}" for name, count in counts.items())
    print(f"Seeded {summary}.")


if __name__ == "__main__":
    asyncio.run(main())
