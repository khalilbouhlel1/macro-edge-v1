"""FRED (Federal Reserve Economic Data) observations."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.data.providers.base import InvalidRecord, Provider, ProviderUnavailable
from app.data.records import EconomicObservationRecord

BASE_URL = "https://api.stlouisfed.org"


class FredProvider(Provider):
    name = "fred"
    kind = "statistical_api"
    requires_key = True
    rate_limit_rpm = 120

    def __init__(self, client, settings, series_keys: Sequence[str]) -> None:
        super().__init__(client, settings)
        self.series_keys = tuple(series_keys)

    async def fetch(self) -> list[Any]:
        api_key = self.settings.fred_api_key
        if not api_key:
            raise ProviderUnavailable("FRED_API_KEY is not configured", disabled=True)
        items: list[dict[str, Any]] = []
        for series_key in self.series_keys:
            response = await self.client.get(
                f"{BASE_URL}/fred/series/observations",
                params={
                    "series_id": series_key,
                    "api_key": api_key,
                    "file_type": "json",
                },
            )
            response.raise_for_status()
            for observation in response.json().get("observations", []):
                items.append({**observation, "series_id": series_key})
        return items

    def normalize(self, raw: Any) -> EconomicObservationRecord:
        value_text = raw.get("value")
        if value_text in (None, ".", ""):
            raise InvalidRecord(f"FRED {raw.get('series_id')} observation without a value")
        try:
            value = Decimal(str(value_text))
        except InvalidOperation as error:
            raise InvalidRecord(f"FRED value is not numeric: {value_text}") from error
        try:
            period = datetime.fromisoformat(str(raw["date"])).replace(tzinfo=UTC)
        except (KeyError, ValueError) as error:
            raise InvalidRecord("FRED observation without a valid date") from error
        return EconomicObservationRecord(
            series_key=str(raw["series_id"]),
            period_at=period,
            value=value,
            vintage=str(raw.get("realtime_end") or raw.get("realtime_start") or "") or None,
            external_id=f"{raw['series_id']}:{raw['date']}",
            payload=dict(raw),
        )
