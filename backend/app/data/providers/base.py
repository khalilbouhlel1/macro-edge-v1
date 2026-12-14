"""Provider base interface: async fetch, normalize, validate."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

import httpx2

from app.config import Settings
from app.data.records import Record


class ProviderError(Exception):
    """A provider could not produce records; the message is safe to show."""


class ProviderUnavailable(ProviderError):
    """No key, network failure, or an unusable response: data is DATA_UNAVAILABLE."""

    def __init__(self, message: str, *, disabled: bool = False) -> None:
        super().__init__(message)
        self.disabled = disabled


class InvalidRecord(ProviderError):
    """One raw item cannot be normalized; it is rejected, never stored."""


class Provider(ABC):
    """One data source. Subclasses declare identity and implement the three steps."""

    name: ClassVar[str]
    kind: ClassVar[str]
    requires_key: ClassVar[bool] = False
    rate_limit_rpm: ClassVar[int | None] = None

    def __init__(self, client: httpx2.AsyncClient, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    @abstractmethod
    async def fetch(self) -> list[Any]:
        """Return raw items (parsed payloads) from the source."""

    @abstractmethod
    def normalize(self, raw: Any) -> Record:
        """Turn one raw item into a normalized record or raise InvalidRecord."""

    def validate(self, record: Record) -> None:
        """Provider-level sanity check; series-level quality runs in the pipeline."""
        if record.kind == "economic_observation" and not record.series_key:
            raise InvalidRecord("economic observation without a series key")
        if record.kind == "market_observation" and not record.symbol:
            raise InvalidRecord("market observation without a symbol")
        if record.kind == "news" and (not record.title or not record.url):
            raise InvalidRecord("news item without a title or url")
