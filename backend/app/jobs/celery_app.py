"""Celery application for background jobs."""

from __future__ import annotations

from celery import Celery

from app.config import load_settings

settings = load_settings()

celery_app = Celery(
    "macro_edge",
    broker=settings.redis_url,
    backend=settings.redis_url,
)
celery_app.conf.update(
    task_acks_late=True,
    task_time_limit=600,
    worker_prefetch_multiplier=1,
    timezone="UTC",
)


@celery_app.task(name="app.jobs.ping")
def ping() -> str:
    return "pong"
