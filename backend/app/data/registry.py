"""Build the provider for a data-source row."""

from __future__ import annotations

from collections.abc import Sequence

import httpx2

from app.config import Settings
from app.data.providers.base import Provider, ProviderError
from app.data.providers.calendar import FredReleasesProvider
from app.data.providers.ecb import EcbProvider
from app.data.providers.fred import FredProvider
from app.data.providers.market import BinanceProvider, CoinGeckoProvider
from app.data.providers.news import RssFeedProvider
from app.models import DataSource

MARKET_SYMBOLS = {"bitcoin": "BTCUSD", "BTCUSDT": "BTCUSD"}


def build_provider(
    source: DataSource,
    client: httpx2.AsyncClient,
    settings: Settings,
    series_keys: Sequence[str],
) -> Provider:
    if source.name == "fred":
        return FredProvider(client, settings, series_keys)
    if source.name == "fred_releases":
        return FredReleasesProvider(client, settings)
    if source.name == "ecb":
        return EcbProvider(client, settings, series_keys)
    if source.name == "coingecko":
        return CoinGeckoProvider(
            client, settings, {key: MARKET_SYMBOLS.get(key, "BTCUSD") for key in series_keys}
        )
    if source.name == "binance":
        return BinanceProvider(
            client, settings, {key: MARKET_SYMBOLS.get(key, "BTCUSD") for key in series_keys}
        )
    if source.kind in ("news_rss", "central_bank_feed"):
        return RssFeedProvider(client, settings, name=source.name, feed_url=source.base_url)
    raise ProviderError(f"No provider implementation for source '{source.name}'")
