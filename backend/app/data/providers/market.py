"""Market prices from CoinGecko and Binance public endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.data.providers.base import InvalidRecord, Provider
from app.data.records import MarketObservationRecord

COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
BINANCE_URL = "https://api.binance.com/api/v3/ticker/price"


class CoinGeckoProvider(Provider):
    name = "coingecko"
    kind = "market_api"
    rate_limit_rpm = 30

    def __init__(self, client, settings, asset_ids: dict[str, str] | None = None) -> None:
        super().__init__(client, settings)
        self.asset_ids = asset_ids or {"bitcoin": "BTCUSD"}

    async def fetch(self) -> list[Any]:
        response = await self.client.get(
            COINGECKO_URL,
            params={"ids": ",".join(self.asset_ids), "vs_currencies": "usd"},
        )
        response.raise_for_status()
        fetched_at = datetime.now(UTC)
        data = response.json()
        return [
            {**entry, "_asset_id": asset_id, "_fetched_at": fetched_at}
            for asset_id, entry in data.items()
        ]

    def normalize(self, raw: Any) -> MarketObservationRecord:
        price_text = (raw.get("usd") if isinstance(raw, dict) else None)
        if price_text is None:
            raise InvalidRecord("CoinGecko entry without a usd price")
        try:
            price = Decimal(str(price_text))
        except InvalidOperation as error:
            raise InvalidRecord(f"CoinGecko price is not numeric: {price_text}") from error
        symbol = self.asset_ids.get(raw["_asset_id"])
        if symbol is None:
            raise InvalidRecord(f"CoinGecko asset {raw['_asset_id']} is not mapped")
        return MarketObservationRecord(
            symbol=symbol,
            observed_at=raw["_fetched_at"],
            price=price,
            unit="price",
            currency="USD",
            payload={"asset_id": raw["_asset_id"], "usd": str(price_text)},
        )


class BinanceProvider(Provider):
    name = "binance"
    kind = "market_api"
    rate_limit_rpm = 60

    def __init__(self, client, settings, pairs: dict[str, str] | None = None) -> None:
        super().__init__(client, settings)
        self.pairs = pairs or {"BTCUSDT": "BTCUSD"}

    async def fetch(self) -> list[Any]:
        items: list[dict[str, Any]] = []
        for pair in self.pairs:
            response = await self.client.get(BINANCE_URL, params={"symbol": pair})
            response.raise_for_status()
            items.append({**response.json(), "_fetched_at": datetime.now(UTC)})
        return items

    def normalize(self, raw: Any) -> MarketObservationRecord:
        price_text = raw.get("price")
        if price_text is None:
            raise InvalidRecord("Binance ticker without a price")
        try:
            price = Decimal(str(price_text))
        except InvalidOperation as error:
            raise InvalidRecord(f"Binance price is not numeric: {price_text}") from error
        pair = str(raw.get("symbol", ""))
        symbol = self.pairs.get(pair)
        if symbol is None:
            raise InvalidRecord(f"Binance pair {pair} is not mapped")
        return MarketObservationRecord(
            symbol=symbol,
            observed_at=raw["_fetched_at"],
            price=price,
            unit="price",
            currency="USD",
            external_id=f"{pair}@{raw['_fetched_at'].isoformat()}",
            payload={"symbol": pair, "price": str(price_text)},
        )
