"""Structured JSON logging through a non-blocking queue, with key redaction."""

from __future__ import annotations

import json
import logging
import logging.handlers
import queue
import re
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import TextIO

REDACTED = "***REDACTED***"

_SECRET_PATTERNS = (
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{8,}"),
    re.compile(r"(?i)((?:api[_-]?key|token|secret)\b\"?\s*[=:]\s*\"?)[A-Za-z0-9._\-]{8,}"),
)

_STANDARD_ATTRIBUTES = frozenset(vars(logging.LogRecord("", 0, "", 0, "", (), None)).keys())

_CONTEXT_FIELDS = (
    "run_id",
    "analysis_id",
    "agent_key",
    "provider",
    "model",
    "prompt_version",
    "route_index",
    "fallback_reason",
    "tokens",
    "latency_ms",
)


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    """Mask known secret values and anything shaped like a credential."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, REDACTED)
    for pattern in _SECRET_PATTERNS:
        if pattern.groups:
            text = pattern.sub(lambda match: match.group(1) + REDACTED, text)
        else:
            text = pattern.sub(REDACTED, text)
    return text


class RedactionFilter(logging.Filter):
    """Redacts a record before it reaches the queue, so secrets never travel."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = tuple(secret for secret in secrets if secret)

    def _clean(self, value: str) -> str:
        return redact(value, self._secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self._clean(str(record.msg))
        if record.args:
            if isinstance(record.args, dict):
                record.args = {key: self._clean(str(value)) for key, value in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    self._clean(arg) if isinstance(arg, str) else arg for arg in record.args
                )
            elif isinstance(record.args, str):
                record.args = self._clean(record.args)
        for key, value in list(vars(record).items()):
            if key not in _STANDARD_ATTRIBUTES and isinstance(value, str):
                setattr(record, key, self._clean(value))
        return True


class JsonFormatter(logging.Formatter):
    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = tuple(secret for secret in secrets if secret)

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in _CONTEXT_FIELDS:
            value = record.__dict__.get(key)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return redact(json.dumps(payload, default=str), self._secrets)


def configure_logging(
    level: str = "INFO",
    secrets: Iterable[str] = (),
    stream: TextIO | None = None,
) -> logging.handlers.QueueListener:
    """Attach a non-blocking JSON queue handler to the root logger.

    Returns the listener so callers (and tests) can stop it, which flushes the queue.
    """
    secret_values = tuple(secret for secret in secrets if secret)
    log_queue: queue.SimpleQueue[logging.LogRecord] = queue.SimpleQueue()

    stream_handler = logging.StreamHandler(stream or sys.stdout)
    stream_handler.setFormatter(JsonFormatter(secret_values))

    queue_handler = logging.handlers.QueueHandler(log_queue)
    queue_handler.addFilter(RedactionFilter(secret_values))

    listener = logging.handlers.QueueListener(log_queue, stream_handler, respect_handler_level=True)

    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.setLevel(level.upper())
    root.addHandler(queue_handler)

    listener.start()
    return listener
