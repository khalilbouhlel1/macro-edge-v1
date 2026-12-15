from __future__ import annotations

from pathlib import Path

import pytest

from app.config import ROOT_DIR, ConfigError, Settings, load_model_routes, load_settings


def make_settings(tmp_path: Path, routes: str | None = None, **overrides) -> Settings:
    values = {
        "_env_file": None,
        "database_url": "postgresql+asyncpg://user:pass@localhost:5432/db",
        "redis_url": "redis://localhost:6379/0",
    }
    if routes is not None:
        path = tmp_path / "model_routes.yaml"
        path.write_text(routes, encoding="utf-8")
        values["model_routes_path"] = path
    values.update(overrides)
    return Settings(**values)


def test_missing_required_env_lists_every_missing_variable(clean_env) -> None:
    with pytest.raises(ConfigError) as info:
        load_settings()
    message = str(info.value)
    assert "DATABASE_URL" in message
    assert "REDIS_URL" in message
    assert ".env.example" in message


def test_settings_load_from_environment(clean_env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    settings = load_settings()
    assert settings.max_debate_rounds == 2
    assert settings.strategist_samples == 1
    assert settings.verifier_second_pass is False
    assert settings.default_horizons == "short,medium,long"


def test_shipped_routes_load_when_no_provider_is_enabled(clean_env) -> None:
    settings = make_settings(Path("."))
    routes = load_model_routes(settings)
    assert "risk_contrarian" in routes.agents
    assert routes.agents["forex_specialist"][0].provider == "openrouter"


def test_relative_model_routes_path_is_resolved_from_repo_root(
    clean_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/db")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("MODEL_ROUTES_PATH", "config/model_routes.yaml")
    settings = load_settings()
    assert settings.model_routes_path == ROOT_DIR / "config" / "model_routes.yaml"


ROUTES_WITH_FILLS = """
providers:
  groq:
    base_url: FILL
    key_env: GROQ_API_KEY
    limits: {rpm: FILL}
agents:
  news_intelligence:
    - {provider: groq, model: FILL}
"""


def test_enabled_provider_with_fills_fails_and_lists_them(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, ROUTES_WITH_FILLS, groq_api_key="test-key")
    with pytest.raises(ConfigError) as info:
        load_model_routes(settings)
    message = str(info.value)
    assert "providers.groq.base_url" in message
    assert "providers.groq.limits.rpm" in message
    assert "agents.news_intelligence[0].model" in message


def test_disabled_provider_with_fills_is_allowed(tmp_path: Path, clean_env) -> None:
    settings = make_settings(tmp_path, ROUTES_WITH_FILLS)
    routes = load_model_routes(settings)
    assert routes.providers["groq"].key_env == "GROQ_API_KEY"


def test_route_with_unknown_provider_is_rejected(tmp_path: Path) -> None:
    routes = """
providers:
  groq: {base_url: "https://example.test", key_env: GROQ_API_KEY}
agents:
  news_intelligence:
    - {provider: nope, model: some-model}
"""
    with pytest.raises(ConfigError, match="unknown provider 'nope'"):
        load_model_routes(make_settings(tmp_path, routes))


def test_invalid_yaml_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_model_routes(make_settings(tmp_path, "providers: [unclosed"))


def test_missing_routes_file_is_rejected(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    settings = settings.model_copy(update={"model_routes_path": tmp_path / "absent.yaml"})
    with pytest.raises(ConfigError, match="Cannot read model routes"):
        load_model_routes(settings)
