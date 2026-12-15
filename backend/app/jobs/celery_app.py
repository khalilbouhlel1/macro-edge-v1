"""Celery application for background jobs and the ingestion schedule."""

from __future__ import annotations

from celery import Celery

from app.config import load_settings

settings = load_settings()

celery_app = Celery(
    "macro_edge",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.jobs.ingest_tasks", "app.jobs.analysis_tasks"],
)
celery_app.conf.update(
    task_acks_late=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    timezone="UTC",
)

INGEST_TASK = "app.jobs.ingest_source"
NEWS_SOURCES = ("fed_press", "boe_news", "boj_news", "news_rss")
MARKET_SOURCES = ("coingecko", "binance")
ECONOMIC_SOURCES = ("fred", "ecb")
CALENDAR_SOURCES = ("fred_releases",)


def _schedule(sources: tuple[str, ...], minutes: int) -> dict[str, dict[str, object]]:
    return {
        f"ingest-{name}": {
            "task": INGEST_TASK,
            "schedule": minutes * 60,
            "args": (name,),
        }
        for name in sources
    }


celery_app.conf.beat_schedule = {
    **_schedule(NEWS_SOURCES, settings.news_refresh_minutes),
    **_schedule(MARKET_SOURCES, settings.market_refresh_minutes),
    **_schedule(ECONOMIC_SOURCES, settings.economic_refresh_minutes),
    **_schedule(CALENDAR_SOURCES, settings.calendar_refresh_minutes),
    "full-analysis": {
        "task": "app.jobs.schedule_full_analysis",
        "schedule": settings.full_analysis_hours * 3600,
    },
    "prune-raw-payloads": {
        "task": "app.jobs.prune_raw_payloads",
        "schedule": 24 * 3600,
    },
    "record-outcomes": {
        "task": "app.jobs.record_outcomes",
        "schedule": 24 * 3600,
    },
}


@celery_app.task(name="app.jobs.ping")
def ping() -> str:
    return "pong"
