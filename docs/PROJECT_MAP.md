# PROJECT_MAP

Update this file at the end of every feature. It is the external memory: a new session starts by reading it.

## [TECH_STACK]
Python, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL, LangGraph, Celery + Redis, one OpenAI-compatible LLM client over free-tier hosted providers (routes in config/model_routes.yaml), Next.js + TypeScript + Tailwind + shadcn/ui, pytest, Vitest, Docker Compose, GitHub Actions.

Pinned versions (verified in official registries 2026-12-13, lockfiles committed):
- Backend (backend/uv.lock): Python 3.14.3 runtime (requires-python >=3.12), FastAPI 0.168.0, uvicorn 0.56.0, Pydantic 2.14.4, pydantic-settings 2.16.4, SQLAlchemy 2.1.10, asyncpg 0.32.0, Alembic 1.20.1, Celery 5.7.0, redis-py 8.2.0, PyYAML 6.0.4, httpx2 2.18.1; dev: pytest 9.2.0, pytest-asyncio 1.5.0, ruff 0.17.7.
- Frontend (frontend/package-lock.json): Node 24.14.1, Next.js 16.5.1, React 19.3.1, TypeScript 5, Vitest 5.1.2, jsdom, Testing Library.
- Services: PostgreSQL 19 (`postgres:19-alpine`), Redis 8.12 (`redis:8.12-alpine`).
- CI actions: actions/checkout@v7, actions/setup-node@v7, astral-sh/setup-uv@v10.

Provider limits and terms as verified at signup: _none yet_

Provider terms (check each before relying on a free tier; prompts carry public data only):
- LLM providers: Groq, OpenRouter, Google (Gemini API), Mistral, Cloudflare Workers AI, NVIDIA NIM. Free tiers are rate limited and may be used for product improvement or training: Google's free tier may use prompts outside the EU/UK/EEA, Mistral's free tier only on opt-in, OpenRouter free models follow their own per-model data policies. NVIDIA and Cloudflare APIs are trial/limited tiers. Record each terms URL when the account is created.
- Data sources store their terms URL in `data_sources` (FRED legal, ECB copyright, Fed/BoE/BoJ website policies, CoinGecko, Binance, Dow Jones).

## [SYSTEM_FLOW]
providers -> validate (series_catalog) -> computed features -> evidence store -> shared agents (parallel) -> specialists (parallel) -> verifier -> contrarian <-> responses (max 2 rounds) -> chief strategist -> final validation -> append-only persist -> API -> dashboard
LLM calls: agent -> router -> rate limiter -> route list (primary, fallbacks) -> repair loop -> verifier
Ingestion: celery beat -> ingest_source task -> provider (fetch, normalize, validate) -> quality (reject or label) -> content-hash dedupe -> raw event + typed projection.

## [ARCHITECTURE]
backend/app: api, data/providers, evidence, features, llm (router, limiter, probe), agents, orchestration, verifier, models, schemas, jobs
config/model_routes.yaml (project root)
frontend/app: dashboard, markets, analysis, news, calendar, providers, settings

Modules built so far (M0):
- backend/app: config (validated settings + model_routes FILL check per enabled provider), logging (JSON, non-blocking queue, key redaction), db (async engine/session, Redis, health checks), models (Base naming conventions, assets), seed (idempotent MVP assets), main (/health, /ready, one {code, message} error shape), jobs (Celery app + ping task)
- backend/alembic: async env.py + 0001 assets migration
- frontend/app: minimal Next.js page with the research-aid notice; Vitest setup
- compose.yaml + compose.prod.yaml, docker/backend.Dockerfile + frontend.Dockerfile, .github/workflows/ci.yml (pytest on Postgres+Redis services, Vitest), .env.example, README

Modules built so far (M1):
- backend/app/models: data_sources, series_catalog, raw_data_events, news_articles, economic_events, economic_observations, market_observations (+ migration 0002)
- backend/app/data: records (normalized record types), providers/base (async fetch, normalize, validate), providers for FRED, ECB, FRED release dates (calendar), CoinGecko, Binance, RSS news/central-bank feeds, registry, quality (reject vs stale/suspect/incomplete, content hash incl. vintage), rate_limit (per-provider sliding window), ingest (dedupe on source_id+content_hash, DATA_UNAVAILABLE, provider status on data_sources)
- backend/app/jobs: ingest_source task + Celery beat schedule (news, market, economic, calendar groups)
- backend/app/seed: idempotent assets, 9 data sources, 8 critical series for the MVP assets
- backend/tests: provider fixtures (FRED, ECB, RSS/Atom, CoinGecko, Binance, FRED releases), quality, rate limiter, ingestion integration against Postgres

Modules built so far (M2):
- backend/app/models: evidence_items (source FK, raw event, series, source URL, published/observed/retrieved timestamps, quality label, verification status, content hash) and asset_factors (+ migration 0003)
- backend/app/evidence: drafts (content-addressed), extraction from news/releases/observations/market rows, store (dedupe on source + hash), verification gate (rejected can never become verified; provenance required), aliases (ev_001 -> UUID, unknown alias rejected), ranking (deterministic order, hard cap of 20)
- backend/app/features: pure math (surprise, changes vs previous and revised previous, yield spread, rate differential, z-score, week-over-week) plus a feature-evidence builder (surprise, change, z-score, 10-year yield spread) stored as evidence items
- backend/app/api/evidence.py: GET /api/v1/evidence/{id} with the {code, message} error shape
- backend/app/seed: asset_factors for the MVP assets (14 factors, all critical)
- backend/tests: every feature function with known inputs/outputs, evidence units, extraction/features/API against Postgres

Modules built so far (M3):
- backend/app/llm: client (one OpenAI-compatible chat client), router (ordered routes, fallback reasons, degraded flag, repair loop max 2, budget charges, breaker, probe modes, vanished model disables its route), limiter (request and token buckets per minute plus day counters, Redis or in-memory store, injectable clock), breaker, budget, structured (reasoning stripping, JSON extraction, Pydantic contract parsing, repair messages), probe (model list, schema/json/none mode and latency stored in provider_probes; on demand via `python -m app.llm.probe`, never at startup)
- backend/app/agents: context (aliased evidence + factor checklist), base (prompt file, router call, contract parsing, report assembly, agent-run recording), recorder (AgentRunEntry + DB repository), shared (news_intelligence, economic_data, central_bank, market_conditions with prompt files and prompt_version v1)
- backend/app/verifier: deterministic checks (unknown alias, fact without evidence, invented number with rounding tolerance, direction versus cited sign, missing and critical factors)
- backend/app/schemas/agent.py: strict AgentOutput/AgentReport/AgentFinding/EvidenceReference/FactorCheck contracts
- backend/app/models: agent_runs, provider_probes (+ migration 0004)
- backend/app/api/providers.py: GET /api/v1/providers (routes per agent, probe mode, latency, provider limits)
- backend/tests: fake replay client, structured parsing/repair, limiter buckets, router fallback/repair/budget/breaker, all four shared agents, verifier, providers API and agent-run persistence against Postgres

Modules built so far (M4):
- backend/app/agents: base generalized (contract/report models, verifier feedback for one regeneration), specialists (forex/EURUSD, gold/XAUUSD, crypto/BTCUSD; one asset each, one assessment per horizon, deterministic verification then one regeneration, asset-scoped failure) with asset-specific prompts
- backend/app/schemas: Horizon, PreliminaryAssessment, SpecialistOutput, SpecialistReport
- backend/app/verifier: assessment coverage (wrong asset, missing/duplicate horizon), factor-check alias checks, optional second-pass LLM verifier behind VERIFIER_SECOND_PASS (fact findings in chunks of 5, different provider than the author)
- backend/app/llm: families (model family used by the contrarian rule), router exclude_provider
- backend/tests: specialist coverage/regeneration/rejection/fan-out/second pass, and the config test that specialists and the contrarian resolve to different model families

Modules built so far (M5):
- backend/app/orchestration: state (serializable MacroState), deps (injected evidence loader, feature builder, persisters, TrackingRecorder for the degraded flag), nodes (ingest, validate/rank/alias, features, shared agents, specialists, verify + findings persistence, contrarian, responses, debate router), graph (LangGraph, contrarian <-> responses loop), runner (checkpointer, resume), runs (idempotency key, create/mark/finish/fail), job (real clients, DB, checkpointer wiring)
- backend/app/agents: contrarian and challenge responder with prompts
- backend/app/schemas/debate.py: Challenge, Response, Contrarian/Response outputs, resolution rules
- backend/app/models: analysis_runs (partial unique index on active idempotency keys), agent_findings, debate_rounds, debate_messages, agent_runs FK (+ migration 0005)
- backend/app/api/analysis.py: POST /api/v1/analysis/run (202 accepted, 409 duplicate, 422 unsupported asset/horizon), GET /api/v1/analysis/{id}
- backend/app/jobs: run_analysis task, scheduled full analysis, beat schedule at FULL_ANALYSIS_HOURS
- dependencies: langgraph 1.3.3, langgraph-checkpoint-postgres 3.3.0, psycopg[binary] 3.3.10
- backend/tests: debate resolution rules, full graph on the fake client, two-round cap with preserved unresolved challenges, degraded run on fallback, killed-run resume from checkpoint, node units, runs API/idempotency/detail against Postgres

Modules built so far (M6):
- backend/app/schemas/assessment.py: AssetAssessment, MarketScenario (bullish/bearish/neutral), StrategistOutput/Report
- backend/app/validation/caps.py: the seven confidence caps in code (critical data, >half critical factors, degraded run, open high challenge, single source, sample disagreement, fewer than two independent sources)
- backend/app/verifier/final.py: the seven final-validation rules with per-rule errors
- backend/app/agents/strategist.py + prompt: chief strategist with STRATEGIST_SAMPLES and direction-disagreement detection
- backend/app/orchestration: strategist, final_validation (one regeneration, then insufficient_data with the errors) and persist nodes; the graph now ends strategist -> final_validation -> persist
- backend/app/models: macro_assessments, market_scenarios, assessment_outcomes (+ migration 0006) and the NOLOGIN application role macro_edge_app with SELECT/INSERT only on output tables
- backend/app/api/assets.py: GET /api/v1/assets/{symbol}/analysis (latest per horizon) and /history (append-only)
- backend/evaluation: harness with schema pass rate, citation validity, hallucinated-number rate, direction hit rate and a baseline regression gate; CI runs it

Modules built so far (M7):
- backend/app/api: dashboard aggregate (latest run, assessments, events, news, provider warnings, stale evidence), feeds (news, calendar with filters), assets list, analysis agents and debate endpoints
- backend/app/openapi.py: OpenAPI export; docs/openapi.json is committed and CI checks it matches the app
- frontend: API helpers (API_INTERNAL_URL on the server, NEXT_PUBLIC_API_URL in the browser), dashboard with a run launcher and polling run progress, asset detail with horizon selector, news, calendar, analysis (progress, agent activity, debate viewer), evidence explorer, providers page; every page carries the research-aid notice; component tests for each view; API types generated with openapi-typescript and checked for freshness in CI
- CI: OpenAPI snapshot diff and generated-types diff

Modules built so far (M8):
- backend/app/seed: all 12 assets and 44 required factors; SUPPORTED_ASSETS covers all 12
- backend/app/agents/specialists.py: class-based coverage (forex 7 pairs, metals 2, crypto 3) with per-asset execution in the graph
- backend/app/data/retention.py + daily prune task: raw payloads pruned after 90 days (configurable), hashes and normalized rows kept
- backend/app/outcomes.py + daily outcome task + GET /api/v1/outcomes/hit-rate: realized moves recorded at horizon end only when prices exist, descriptive hit rate by confidence
- scripts/backup.sh, scripts/restore.sh: pg_dump/pg_restore; a restore was verified with identical row counts
- README rewritten: install, free keys, model routes, run, backup, restore, add a provider
- CI: pip-audit and npm audit
- 12-asset full-graph integration test on recorded data

## [ORPHANS & PENDING]
Anything written but not wired in, or planned but not done. Remove an entry the moment it is completed.
- 2026-12-14: Compose stack verified on this machine: all seven services healthy (migrate exits 0), migrations at head, seed idempotent, /health and /ready 200, frontend 200, pytest 164 passed against the Compose Postgres, live ingestion (coingecko, fed_press) stored with provenance, and the Postgres checkpointer verified in the worker container (AsyncPostgresSaver). It cannot load on the Windows host (psycopg DLL blocked by application control policy), so host tests use InMemorySaver. Postgres 19 data volume must be `/var/lib/postgresql` (not `/var/lib/postgresql/data`).
- 2026-12-14: config/model_routes.yaml filled with the real providers, base URLs and free-tier model ids from each provider's model list. Provider limits are still unknown (left out on purpose): copy them from the dashboards into the file. The Groq key returns 403 on /models, so no agent route uses Groq.
- The capability probe runs on demand only (`python -m app.llm.probe`), not at startup: startup must not depend on provider availability. Remaining-quota estimates are not exposed by GET /providers yet.
- Run status `partial` on budget exhaustion is not enforced by the graph yet; the budget itself already refuses further calls.
- finding_evidence table and "related findings" in GET /evidence: deferred to M4/M5 (decision 2026-12-14) because agent_findings does not exist yet.
- rate_differential and week_over_week are implemented and tested but not stored as evidence yet: the MVP series catalog has no second policy-rate series and no weekly series.
- Evidence extraction and feature computation are library functions; the run graph (M5) is what calls them.
- Metals and spot-FX price source (open decision, resolved as DATA_UNAVAILABLE): no free source is configured for XAUUSD or EURUSD spot prices, and terms could not be checked in this session (no web access). Price-dependent checks return DATA_UNAVAILABLE; EURUSD is covered by the ECB reference rate and BTCUSD by CoinGecko/Binance. Revisit when a source with acceptable terms is chosen (add a provider, series rows and a key if needed).
- FRED and FRED release dates need FRED_API_KEY in .env; without it they report disabled with the reason stored (tested).
- M8 is implemented except the items below; its goal "ORPHANS & PENDING is empty" is therefore not met yet.
- Optional tracing (Langfuse/Phoenix) and SSE through Redis pub/sub are not built: the spec marks both optional.
- Host-side pytest is no longer possible on this Windows machine (application control policy blocks the SQLAlchemy and psycopg DLLs). Run backend tests in Docker: `docker compose run --rm -v "$($PWD.Path)/backend:/workspace" -w /workspace -e TEST_DATABASE_URL=postgresql+asyncpg://macro_edge:macro_edge_dev@postgres:5432/macro_edge_test backend sh -c "uv sync --frozen --dev -q --project /app && /app/.venv/bin/python -m pytest -q"`, or let CI run them.
- GET /news does not filter by asset or importance yet: those columns do not exist on news_articles.
- shadcn/ui is not set up yet (Tailwind CSS v4 is configured and used for the UI).
- The evaluation golden set currently has 3 recorded fixture cases, not the 20-30 real point-in-time cases the spec asks for: real cases need recorded live model runs (free-tier quota). The direction hit rate on 3 fixture cases is not a claim about anything.
- A real-model end-to-end run (POST /analysis/run with live provider keys) has not been triggered yet: it would spend free-tier quota and should be run when the user is ready.
- agent_messages table: not built yet (agent_runs and debate_messages cover the MVP needs).
