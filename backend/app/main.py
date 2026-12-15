"""FastAPI application: health, readiness and the error shape."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.analysis import router as analysis_router
from app.api.assets import router as assets_router
from app.api.dashboard import router as dashboard_router
from app.api.evidence import router as evidence_router
from app.api.feeds import router as feeds_router
from app.api.providers import router as providers_router
from app.config import Settings, load_model_routes, load_settings
from app.db import (
    check_database,
    check_redis,
    create_engine,
    create_redis,
    create_session_factory,
)
from app.errors import ApiError
from app.logging import configure_logging

logger = logging.getLogger(__name__)


def get_engine(request: Request) -> AsyncEngine:
    return request.app.state.engine


def get_redis_client(request: Request) -> Redis:
    return request.app.state.redis


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        routes = load_model_routes(resolved)
        listener = configure_logging(
            resolved.log_level, secrets=tuple(resolved.provider_keys().values())
        )

        engine = create_engine(resolved.database_url)
        redis = create_redis(resolved.redis_url)
        app.state.settings = resolved
        app.state.model_routes = routes
        app.state.engine = engine
        app.state.redis = redis
        app.state.session_factory = create_session_factory(engine)
        from app.jobs.analysis_tasks import enqueue_analysis

        app.state.enqueue_analysis = enqueue_analysis
        logger.info(
            "backend started",
            extra={
                "env": resolved.app_env,
                "supported_assets": resolved.supported_assets,
                "enabled_providers": ",".join(resolved.provider_keys()) or "none",
            },
        )
        try:
            yield
        finally:
            await redis.aclose()
            await engine.dispose()
            listener.stop()

    app = FastAPI(title="MACRO EDGE AI", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved.frontend_url],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )

    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, error: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={"code": error.code, "message": error.message},
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready(
        engine: AsyncEngine = Depends(get_engine),
        redis: Redis = Depends(get_redis_client),
    ) -> dict[str, object]:
        results = await asyncio.gather(
            check_database(engine), check_redis(redis), return_exceptions=True
        )
        checks = {"database": "ok", "redis": "ok"}
        failures: list[str] = []
        for name, result in zip(checks, results, strict=True):
            if isinstance(result, BaseException):
                checks[name] = "error"
                failures.append(f"{name}: {result}")
        if failures:
            raise ApiError(503, "NOT_READY", "; ".join(failures))
        return {"status": "ready", "checks": checks}

    app.include_router(evidence_router, prefix="/api/v1")
    app.include_router(providers_router, prefix="/api/v1")
    app.include_router(analysis_router, prefix="/api/v1")
    app.include_router(assets_router, prefix="/api/v1")
    app.include_router(dashboard_router, prefix="/api/v1")
    app.include_router(feeds_router, prefix="/api/v1")

    return app
