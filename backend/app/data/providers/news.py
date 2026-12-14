"""News and central-bank press RSS feeds."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

from app.data.providers.base import InvalidRecord, Provider
from app.data.records import NewsRecord


def parse_rss_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_rss(xml_text: str) -> list[dict[str, Any]]:
    """Parse RSS 2.0 or Atom into plain dicts (no network, no state)."""
    root = ET.fromstring(xml_text)
    items: list[dict[str, Any]] = []
    for item in root.iter("item"):
        items.append(
            {
                "title": (item.findtext("title") or "").strip(),
                "url": (item.findtext("link") or "").strip(),
                "summary": (item.findtext("description") or "").strip() or None,
                "published": item.findtext("pubDate"),
            }
        )
    atom = "{http://www.w3.org/2005/Atom}"
    for entry in root.iter(f"{atom}entry"):
        link = entry.find(f"{atom}link")
        items.append(
            {
                "title": (entry.findtext(f"{atom}title") or "").strip(),
                "url": (link.get("href") if link is not None else "") or "",
                "summary": (entry.findtext(f"{atom}summary") or "").strip() or None,
                "published": entry.findtext(f"{atom}updated"),
            }
        )
    return items


class RssFeedProvider(Provider):
    kind = "news_rss"
    rate_limit_rpm = 30

    def __init__(self, client, settings, *, name: str, feed_url: str) -> None:
        super().__init__(client, settings)
        self.name = name
        self.feed_url = feed_url

    async def fetch(self) -> list[Any]:
        response = await self.client.get(self.feed_url)
        response.raise_for_status()
        return parse_rss(response.text)

    def normalize(self, raw: Any) -> NewsRecord:
        title = (raw.get("title") or "").strip()
        url = (raw.get("url") or "").strip()
        if not title or not url:
            raise InvalidRecord("RSS item without a title or link")
        published = parse_rss_date(raw.get("published"))
        return NewsRecord(
            title=title,
            url=url,
            summary=raw.get("summary"),
            published_at=published,
            observed_at=published,
            external_id=url,
            payload={"title": title, "link": url, "published": raw.get("published")},
        )
