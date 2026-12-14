"""ECB Data Portal (SDMX CSV) observations."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.data.providers.base import InvalidRecord, Provider
from app.data.records import EconomicObservationRecord

BASE_URL = "https://data-api.ecb.europa.eu/service/data"


def parse_period(value: str) -> datetime:
    """SDMX TIME_PERIOD: daily (YYYY-MM-DD) or monthly (YYYY-MM)."""
    if len(value) == 7:
        return datetime.fromisoformat(f"{value}-01").replace(tzinfo=UTC)
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


class EcbProvider(Provider):
    name = "ecb"
    kind = "statistical_api"
    rate_limit_rpm = 60

    def __init__(self, client, settings, series_keys: Sequence[str]) -> None:
        super().__init__(client, settings)
        self.series_keys = tuple(series_keys)

    async def fetch(self) -> list[Any]:
        items: list[dict[str, Any]] = []
        for series_key in self.series_keys:
            response = await self.client.get(
                f"{BASE_URL}/{series_key}", params={"format": "csvdata"}
            )
            response.raise_for_status()
            reader = csv.DictReader(io.StringIO(response.text))
            for row in reader:
                items.append({**row, "_series_key": series_key})
        return items

    def normalize(self, raw: Any) -> EconomicObservationRecord:
        value_text = raw.get("OBS_VALUE")
        if value_text in (None, ""):
            raise InvalidRecord("ECB observation without a value")
        try:
            value = Decimal(str(value_text))
        except InvalidOperation as error:
            raise InvalidRecord(f"ECB value is not numeric: {value_text}") from error
        try:
            period = parse_period(str(raw["TIME_PERIOD"]))
        except (KeyError, ValueError) as error:
            raise InvalidRecord("ECB observation without a valid period") from error
        # SDMX UNIT/CURRENCY describe the series, not the observation; the
        # series catalog is the authority for unit and currency.
        return EconomicObservationRecord(
            series_key=str(raw["_series_key"]),
            period_at=period,
            value=value,
            external_id=f"{raw['_series_key']}:{raw['TIME_PERIOD']}",
            payload=dict(raw),
        )
