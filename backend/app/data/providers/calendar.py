"""Economic calendar from official FRED release dates."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.data.providers.base import InvalidRecord, Provider, ProviderUnavailable
from app.data.records import EconomicEventRecord

BASE_URL = "https://api.stlouisfed.org"


class FredReleasesProvider(Provider):
    name = "fred_releases"
    kind = "calendar"
    requires_key = True
    rate_limit_rpm = 60

    async def fetch(self) -> list[Any]:
        api_key = self.settings.fred_api_key
        if not api_key:
            raise ProviderUnavailable("FRED_API_KEY is not configured", disabled=True)
        response = await self.client.get(
            f"{BASE_URL}/fred/releases/dates",
            params={
                "api_key": api_key,
                "file_type": "json",
                "include_release_dates_with_no_data": "false",
            },
        )
        response.raise_for_status()
        return list(response.json().get("release_dates", []))

    def normalize(self, raw: Any) -> EconomicEventRecord:
        date_text = raw.get("date")
        if not date_text:
            raise InvalidRecord("FRED release date without a date")
        try:
            scheduled = datetime.fromisoformat(str(date_text)).replace(tzinfo=UTC)
        except ValueError as error:
            raise InvalidRecord(f"FRED release date is invalid: {date_text}") from error
        release_id = raw.get("release_id")
        release_name = str(raw.get("release_name") or f"FRED release {release_id}")
        return EconomicEventRecord(
            event_name=release_name,
            currency=None,
            scheduled_at=scheduled,
            importance="unknown",
            source_url=f"https://fred.stlouisfed.org/release?rid={release_id}",
            external_id=f"{release_id}:{date_text}",
            payload=dict(raw),
        )
