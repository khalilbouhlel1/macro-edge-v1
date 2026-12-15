"""Validated application settings and model-route loading.

Every value comes from the environment or ``.env``; nothing secret is ever
logged. ``config/model_routes.yaml`` is shipped with ``FILL`` placeholders and
is validated at startup: a provider counts as enabled only when its key
environment variable is set, and an enabled provider must have no ``FILL``
left anywhere in its configuration or routes.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_ROUTES_PATH = ROOT_DIR / "config" / "model_routes.yaml"
ENV_FILES: tuple[Path, ...] | None = (ROOT_DIR / ".env", Path(".env"))

FILL = "FILL"

# Maps the env var named in model_routes.yaml to the settings field holding it.
PROVIDER_KEY_FIELDS: Mapping[str, str] = {
    "GROQ_API_KEY": "groq_api_key",
    "OPENROUTER_API_KEY": "openrouter_api_key",
    "GOOGLE_API_KEY": "google_api_key",
    "MISTRAL_API_KEY": "mistral_api_key",
    "CLOUDFLARE_API_KEY": "cloudflare_api_key",
    "NVIDIA_API_KEY": "nvidia_api_key",
}


class ConfigError(Exception):
    """Configuration is missing or invalid; the message is safe to show."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = "dev"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    frontend_url: str = "http://localhost:3000"
    log_level: str = "INFO"

    database_url: str
    redis_url: str
    model_routes_path: Path = DEFAULT_MODEL_ROUTES_PATH

    groq_api_key: str | None = None
    openrouter_api_key: str | None = None
    google_api_key: str | None = None
    mistral_api_key: str | None = None
    cloudflare_api_key: str | None = None
    nvidia_api_key: str | None = None

    # Data-provider keys (separate from the LLM providers above).
    fred_api_key: str | None = None

    news_refresh_minutes: int = 30
    calendar_refresh_minutes: int = 60
    market_refresh_minutes: int = 15
    economic_refresh_minutes: int = 360
    raw_payload_retention_days: int = 90
    full_analysis_hours: int = 12
    max_debate_rounds: int = 2
    strategist_samples: int = 1
    verifier_second_pass: bool = False
    default_horizons: str = "short,medium,long"
    supported_assets: str = (
        "XAUUSD,XAGUSD,EURUSD,GBPUSD,USDJPY,AUDUSD,USDCAD,USDCHF,NZDUSD,BTCUSD,ETHUSD,SOLUSD"
    )
    run_call_budget: int = 60
    run_token_budget: int = 200_000

    def provider_keys(self) -> dict[str, str]:
        """Env var name -> value, for the provider keys that are set."""
        keys: dict[str, str] = {}
        for env_name, field_name in PROVIDER_KEY_FIELDS.items():
            value = getattr(self, field_name)
            if value:
                keys[env_name] = value
        return keys

    @field_validator("model_routes_path")
    @classmethod
    def _resolve_model_routes_path(cls, value: Path) -> Path:
        # Relative paths in .env are relative to the repository root, not to
        # whatever directory a process (uvicorn, celery, alembic) runs from.
        return value if value.is_absolute() else ROOT_DIR / value


def load_settings() -> Settings:
    try:
        return Settings(_env_file=ENV_FILES)
    except ValidationError as exc:
        problems = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error["loc"]) or "settings"
            problems.append(f"{location.upper()}: {error['msg']}")
        hint = "Copy .env.example to .env and fill in the values."
        raise ConfigError(
            "Invalid configuration:\n  - " + "\n  - ".join(problems) + f"\n{hint}"
        ) from exc


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    base_url: str
    key_env: str
    limits: Mapping[str, Any] = field(default_factory=dict)
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class RouteEntry:
    provider: str
    model: str


@dataclass(frozen=True)
class ModelRoutes:
    providers: Mapping[str, ProviderConfig]
    agents: Mapping[str, tuple[RouteEntry, ...]]

    def is_enabled(self, provider: str, keys: Mapping[str, str]) -> bool:
        return self.providers[provider].key_env in keys


def _collect_fills(node: Any, path: str, found: list[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _collect_fills(value, f"{path}.{key}" if path else str(key), found)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _collect_fills(value, f"{path}[{index}]", found)
    elif isinstance(node, str) and node.strip() == FILL:
        found.append(path)


def _expect_mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"Model routes: {where} must be a mapping.")
    return value


def _parse_routes(document: Any) -> ModelRoutes:
    root = _expect_mapping(document, "the document")
    raw_providers = _expect_mapping(root.get("providers"), "'providers'")
    providers: dict[str, ProviderConfig] = {}
    for name, raw_config in raw_providers.items():
        config = _expect_mapping(raw_config, f"providers.{name}")
        key_env = config.get("key_env")
        if not isinstance(key_env, str) or not key_env:
            raise ConfigError(f"Model routes: providers.{name}.key_env must be a name.")
        base_url = config.get("base_url")
        if not isinstance(base_url, str):
            raise ConfigError(f"Model routes: providers.{name}.base_url must be a string.")
        providers[str(name)] = ProviderConfig(
            name=str(name),
            base_url=base_url,
            key_env=key_env,
            limits=config.get("limits") or {},
            raw=config,
        )

    raw_agents = _expect_mapping(root.get("agents"), "'agents'")
    agents: dict[str, tuple[RouteEntry, ...]] = {}
    for agent, raw_routes in raw_agents.items():
        if not isinstance(raw_routes, list) or not raw_routes:
            raise ConfigError(f"Model routes: agents.{agent} must be a non-empty list.")
        entries: list[RouteEntry] = []
        for index, raw_entry in enumerate(raw_routes):
            entry = _expect_mapping(raw_entry, f"agents.{agent}[{index}]")
            provider = entry.get("provider")
            model = entry.get("model")
            if not isinstance(provider, str) or not isinstance(model, str):
                raise ConfigError(
                    f"Model routes: agents.{agent}[{index}] needs a provider and a model."
                )
            if provider not in providers:
                raise ConfigError(
                    f"Model routes: agents.{agent}[{index}] uses unknown provider '{provider}'."
                )
            entries.append(RouteEntry(provider=provider, model=model))
        agents[str(agent)] = tuple(entries)
    return ModelRoutes(providers=providers, agents=agents)


def load_model_routes(settings: Settings) -> ModelRoutes:
    path = settings.model_routes_path
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Cannot read model routes at {path}: {exc}") from exc
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Model routes at {path} are not valid YAML: {exc}") from exc

    routes = _parse_routes(document)
    keys = settings.provider_keys()

    fills: list[str] = []
    for name, provider in routes.providers.items():
        if provider.key_env in keys:
            _collect_fills(provider.raw, f"providers.{name}", fills)
    for agent, entries in routes.agents.items():
        for index, entry in enumerate(entries):
            if routes.is_enabled(entry.provider, keys):
                _collect_fills(
                    {"provider": entry.provider, "model": entry.model},
                    f"agents.{agent}[{index}]",
                    fills,
                )

    unique_fills = list(dict.fromkeys(fills))
    if unique_fills:
        detail = "\n  - ".join(unique_fills)
        hint = "Fill them from the provider dashboard, or remove a limit you do not know."
        raise ConfigError(
            f"Model routes at {path} still contain FILL for enabled providers:\n"
            f"  - {detail}\n{hint}"
        )
    return routes


if __name__ == "__main__":  # pragma: no cover - manual diagnostic
    try:
        loaded = load_settings()
        load_model_routes(loaded)
    except ConfigError as error:
        raise SystemExit(str(error)) from None
    print("Configuration OK.")
    print(f"Enabled providers: {', '.join(loaded.provider_keys()) or 'none'}")
    print(f"Supported assets: {loaded.supported_assets}")
