"""Provider and route status."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ModelRoutes, Settings
from app.db import get_session
from app.models import ProviderProbe

router = APIRouter(tags=["providers"])


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_model_routes(request: Request) -> ModelRoutes:
    return request.app.state.model_routes


class ProviderOut(BaseModel):
    name: str
    base_url: str
    key_configured: bool
    limits: dict[str, Any]


class RouteOut(BaseModel):
    provider: str
    model: str
    probe_mode: str | None = None
    latency_ms: int | None = None
    checked_at: datetime | None = None


class AgentRoutesOut(BaseModel):
    agent: str
    routes: list[RouteOut]


class ProvidersOut(BaseModel):
    providers: list[ProviderOut]
    agents: list[AgentRoutesOut]


@router.get("/providers", response_model=ProvidersOut)
async def list_providers(
    settings: Settings = Depends(get_settings),
    routes: ModelRoutes = Depends(get_model_routes),
    session: AsyncSession = Depends(get_session),
) -> ProvidersOut:
    probes = {
        (probe.provider, probe.model): probe
        for probe in (await session.scalars(select(ProviderProbe))).all()
    }
    keys = settings.provider_keys()
    return ProvidersOut(
        providers=[
            ProviderOut(
                name=name,
                base_url=provider.base_url,
                key_configured=provider.key_env in keys,
                limits=dict(provider.limits),
            )
            for name, provider in routes.providers.items()
        ],
        agents=[
            AgentRoutesOut(
                agent=agent,
                routes=[
                    RouteOut(
                        provider=entry.provider,
                        model=entry.model,
                        probe_mode=probe.schema_mode if probe else None,
                        latency_ms=probe.latency_ms if probe else None,
                        checked_at=probe.checked_at if probe else None,
                    )
                    for entry in entries
                    for probe in [probes.get((entry.provider, entry.model))]
                ],
            )
            for agent, entries in routes.agents.items()
        ],
    )
