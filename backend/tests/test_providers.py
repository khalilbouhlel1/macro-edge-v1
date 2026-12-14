from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.config import Settings
from app.data.providers.base import InvalidRecord
from app.data.providers.calendar import FredReleasesProvider
from app.data.providers.ecb import EcbProvider, parse_period
from app.data.providers.fred import FredProvider
from app.data.providers.market import BinanceProvider, CoinGeckoProvider
from app.data.providers.news import RssFeedProvider, parse_rss, parse_rss_date

FIXTURES = Path(__file__).parent / "fixtures"


def make_settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        redis_url="redis://localhost:6379/0",
        _env_file=None,
    )


def test_fred_normalizes_observation() -> None:
    document = json.loads((FIXTURES / "fred_observations.json").read_text(encoding="utf-8"))
    provider = FredProvider(None, make_settings(), ["DFII10"])
    raw = {**document["observations"][0], "series_id": "DFII10"}

    record = provider.normalize(raw)

    assert record.series_key == "DFII10"
    assert record.value == Decimal("4.12")
    assert record.period_at == datetime(2026, 12, 12, tzinfo=UTC)
    assert record.vintage == "2026-12-13"


def test_fred_rejects_missing_value() -> None:
    document = json.loads((FIXTURES / "fred_observations.json").read_text(encoding="utf-8"))
    provider = FredProvider(None, make_settings(), ["DFII10"])
    raw = {**document["observations"][1], "series_id": "DFII10"}

    with pytest.raises(InvalidRecord):
        provider.normalize(raw)


def test_ecb_normalizes_csv_rows() -> None:
    rows = list(
        csv.DictReader(
            io.StringIO((FIXTURES / "ecb_observations.csv").read_text(encoding="utf-8"))
        )
    )
    provider = EcbProvider(None, make_settings(), ["EXR/D.USD.EUR.SP00.A"])
    record = provider.normalize({**rows[0], "_series_key": "EXR/D.USD.EUR.SP00.A"})

    assert record.value == Decimal("1.0842")
    assert record.period_at == datetime(2026, 12, 12, tzinfo=UTC)
    assert record.unit is None  # the series catalog is the authority


def test_ecb_rejects_missing_value() -> None:
    rows = list(
        csv.DictReader(
            io.StringIO((FIXTURES / "ecb_observations.csv").read_text(encoding="utf-8"))
        )
    )
    provider = EcbProvider(None, make_settings(), ["EXR/D.USD.EUR.SP00.A"])

    with pytest.raises(InvalidRecord):
        provider.normalize({**rows[2], "_series_key": "EXR/D.USD.EUR.SP00.A"})


def test_ecb_monthly_period() -> None:
    assert parse_period("2026-11") == datetime(2026, 11, 1, tzinfo=UTC)


def test_rss_parses_news_and_normalizes() -> None:
    xml = (FIXTURES / "rss_news.xml").read_text(encoding="utf-8")
    items = parse_rss(xml)
    assert len(items) == 2

    provider = RssFeedProvider(
        None, make_settings(), name="fed_press", feed_url="https://example.test/rss"
    )
    record = provider.normalize(items[0])

    assert record.title == "Federal Reserve issues FOMC statement"
    assert record.published_at == datetime(2026, 12, 10, 19, 0, tzinfo=UTC)


def test_rss_parses_atom() -> None:
    xml = (FIXTURES / "rss_atom.xml").read_text(encoding="utf-8")
    items = parse_rss(xml)

    assert len(items) == 1
    assert items[0]["url"] == "https://www.bankofengland.co.uk/news/2026/december/mpc-decision"


def test_rss_date_parsing() -> None:
    assert parse_rss_date("Wed, 10 Dec 2026 19:00:00 GMT") == datetime(
        2026, 12, 10, 19, 0, tzinfo=UTC
    )
    assert parse_rss_date(None) is None
    assert parse_rss_date("not a date") is None


def test_coingecko_normalizes_price() -> None:
    data = json.loads((FIXTURES / "coingecko_price.json").read_text(encoding="utf-8"))
    fetched_at = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    provider = CoinGeckoProvider(None, make_settings(), {"bitcoin": "BTCUSD"})
    raw = {**data["bitcoin"], "_asset_id": "bitcoin", "_fetched_at": fetched_at}

    record = provider.normalize(raw)

    assert record.symbol == "BTCUSD"
    assert record.price == Decimal("97412.55")
    assert record.observed_at == fetched_at


def test_binance_normalizes_ticker() -> None:
    data = json.loads((FIXTURES / "binance_ticker.json").read_text(encoding="utf-8"))
    fetched_at = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    provider = BinanceProvider(None, make_settings(), {"BTCUSDT": "BTCUSD"})

    record = provider.normalize({**data, "_fetched_at": fetched_at})

    assert record.symbol == "BTCUSD"
    assert record.price == Decimal("97410.20")


def test_fred_releases_normalizes() -> None:
    document = json.loads(
        (FIXTURES / "fred_release_dates.json").read_text(encoding="utf-8")
    )
    provider = FredReleasesProvider(None, make_settings())

    record = provider.normalize(document["release_dates"][0])

    assert record.event_name == "Employment Situation"
    assert record.scheduled_at == datetime(2026, 12, 18, tzinfo=UTC)
