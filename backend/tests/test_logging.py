from __future__ import annotations

import io
import json
import logging

from app.logging import REDACTED, configure_logging, redact


def test_log_line_with_api_key_is_redacted() -> None:
    stream = io.StringIO()
    root = logging.getLogger()
    previous_handlers, previous_level = list(root.handlers), root.level
    listener = configure_logging("INFO", secrets=["super-secret-value"], stream=stream)
    try:
        logging.getLogger("test.redaction").info(
            "calling provider with key %s",
            "super-secret-value",
            extra={"provider": "groq", "run_id": "run-1"},
        )
    finally:
        listener.stop()
        root.handlers[:] = previous_handlers
        root.setLevel(previous_level)

    output = stream.getvalue().strip()
    assert "super-secret-value" not in output
    payload = json.loads(output.splitlines()[-1])
    assert payload["message"] == f"calling provider with key {REDACTED}"
    assert payload["provider"] == "groq"
    assert payload["run_id"] == "run-1"
    assert payload["level"] == "INFO"
    assert "timestamp" in payload


def test_credential_shapes_are_redacted_without_being_registered() -> None:
    assert "sk-abcdefgh12345678" not in redact("key sk-abcdefgh12345678 used")
    assert redact("Authorization: Bearer abcdef123456") == f"Authorization: Bearer {REDACTED}"
    assert "hunter2hunter2" not in redact('api_key: "hunter2hunter2"')
