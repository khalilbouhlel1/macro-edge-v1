from __future__ import annotations

import os

import pytest

from app import config

PROVIDER_KEY_VARS = (
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "GOOGLE_API_KEY",
    "MISTRAL_API_KEY",
    "CLOUDFLARE_API_KEY",
    "NVIDIA_API_KEY",
)


@pytest.fixture
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    return url


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """No .env file and no inherited configuration: tests are hermetic."""
    monkeypatch.setattr(config, "ENV_FILES", None)
    for name in ("DATABASE_URL", "REDIS_URL", "MODEL_ROUTES_PATH", *PROVIDER_KEY_VARS):
        monkeypatch.delenv(name, raising=False)
