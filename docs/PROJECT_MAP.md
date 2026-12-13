# PROJECT_MAP

Update this file at the end of every feature. It is the external memory: a new session starts by reading it.

## [TECH_STACK]
Python, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL, LangGraph, Celery + Redis, one OpenAI-compatible LLM client over free-tier hosted providers (routes in config/model_routes.yaml), Next.js + TypeScript + Tailwind + shadcn/ui, pytest, Vitest, Docker Compose, GitHub Actions.

Pinned versions (verified in official registries 2026-12-13, lockfiles committed):
- Backend (backend/uv.lock): Python 3.14.3 runtime (requires-python >=3.12), FastAPI 0.168.0, uvicorn 0.56.0, Pydantic 2.14.4, pydantic-settings 2.16.4, SQLAlchemy 2.1.10, asyncpg 0.32.0, Alembic 1.20.1, Celery 5.7.0, redis-py 8.2.0, PyYAML 6.0.4; dev: pytest 9.2.0, pytest-asyncio 1.5.0, httpx2 2.18.1, ruff 0.17.7.
- Frontend (frontend/package-lock.json): Node 24.14.1, Next.js 16.5.1, React 19.3.1, TypeScript 5, Vitest 5.1.2, jsdom, Testing Library.
- Services: PostgreSQL 19 (`postgres:19-alpine`), Redis 8.12 (`redis:8.12-alpine`).
- CI actions: actions/checkout@v7, actions/setup-node@v7, astral-sh/setup-uv@v10.

Provider limits and terms as verified at signup: _none yet_

## [SYSTEM_FLOW]
providers -> validate (series_catalog) -> computed features -> evidence store -> shared agents (parallel) -> specialists (parallel) -> verifier -> contrarian <-> responses (max 2 rounds) -> chief strategist -> final validation -> append-only persist -> API -> dashboard
LLM calls: agent -> router -> rate limiter -> route list (primary, fallbacks) -> repair loop -> verifier

## [ARCHITECTURE]
backend/app: api, data/providers, evidence, features, llm (router, limiter, probe), agents, orchestration, verifier, models, schemas, jobs
config/model_routes.yaml (project root)
frontend/app: dashboard, markets, analysis, news, calendar, providers, settings

Modules built so far (M0):
- backend/app: config (validated settings + model_routes FILL check per enabled provider), logging (JSON, non-blocking queue, key redaction), db (async engine/session, Redis, health checks), models (Base naming conventions, assets), seed (idempotent MVP assets), main (/health, /ready, one {code, message} error shape), jobs (Celery app + ping task)
- backend/alembic: async env.py + 0001 assets migration
- frontend/app: minimal Next.js page with the research-aid notice; Vitest setup
- compose.yaml + compose.prod.yaml, docker/backend.Dockerfile + frontend.Dockerfile, .github/workflows/ci.yml (pytest on Postgres+Redis services, Vitest), .env.example, README

## [ORPHANS & PENDING]
Anything written but not wired in, or planned but not done. Remove an entry the moment it is completed.
- M0: code complete and unit-tested locally. Docker-dependent goal checks pending until Docker Desktop is installed: `docker compose up` with every service healthy, migrations upgrade/rollback against real Postgres, seed, `/ready` with real database and Redis, first CI run.
- backend/tests/test_integration.py skips until TEST_DATABASE_URL points at a disposable Postgres.
- M1 through M8: not started.
- Open decision: metals and spot-FX price source (terms check in M1).
