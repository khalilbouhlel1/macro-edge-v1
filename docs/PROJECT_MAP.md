# PROJECT_MAP

Update this file at the end of every feature. It is the external memory: a new session starts by reading it.

## [TECH_STACK]
Python, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL, LangGraph, Celery + Redis, one OpenAI-compatible LLM client over free-tier hosted providers (routes in config/model_routes.yaml), Next.js + TypeScript + Tailwind + shadcn/ui, pytest, Vitest, Docker Compose, GitHub Actions.
Pinned versions (fill in at M0 with verification date): _none yet_
Provider limits and terms as verified at signup: _none yet_

## [SYSTEM_FLOW]
providers -> validate (series_catalog) -> computed features -> evidence store -> shared agents (parallel) -> specialists (parallel) -> verifier -> contrarian <-> responses (max 2 rounds) -> chief strategist -> final validation -> append-only persist -> API -> dashboard
LLM calls: agent -> router -> rate limiter -> route list (primary, fallbacks) -> repair loop -> verifier

## [ARCHITECTURE]
backend/app: api, data/providers, evidence, features, llm (router, limiter, probe), agents, orchestration, verifier, models, schemas, jobs
config/model_routes.yaml (project root)
frontend/app: dashboard, markets, analysis, news, calendar, providers, settings
Modules built so far: _none_

## [ORPHANS & PENDING]
Anything written but not wired in, or planned but not done. Remove an entry the moment it is completed.
- M0 through M8: not started
- Open decision: metals and spot-FX price source (terms check in M1)
