# MACRO EDGE AI - project rules (always loaded, keep short)

Macro-intelligence app. It ingests free economic, central-bank, news and market data, stores it as evidence, runs a multi-agent LangGraph analysis with a mandatory contrarian debate, and produces bullish, bearish and neutral scenarios per asset and horizon. Research aid only: no trading, no numeric probabilities.
Models are free-tier hosted APIs (several providers, one key each). No local models.

MVP assets: XAUUSD, EURUSD, BTCUSD. Later: GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD, XAGUSD, ETHUSD, SOLUSD.
Horizons: short (1-5 trading days), medium (1-4 weeks), long (1-3 months). Crypto counts calendar days.

## Stack
Python, FastAPI, Pydantic v2, SQLAlchemy 2 async, Alembic, PostgreSQL, LangGraph with the Postgres checkpointer, Celery + beat + Redis, one OpenAI-compatible LLM client for all providers, Next.js + TypeScript + Tailwind + shadcn/ui, pytest, Vitest, Docker Compose, GitHub Actions.
Check current stable versions in official registries before pinning. Commit lockfiles. No deprecated APIs.

## How to work
1. Read only the milestone file you were given and the spec files it names.
2. State 3-5 assumptions. If a requirement is ambiguous, ask. Never guess silently.
3. Per feature: write the failing test for the goal, implement the minimum, run all tests, update docs/PROJECT_MAP.md.
4. Do not start the next milestone until this one's goal passes.
5. Stay in scope. No extra features, no speculative abstractions. Shared module only with 2+ callers. Edit surgically and match existing style. No TODO comments or placeholders.
6. If the conversation gets long, write progress into docs/PROJECT_MAP.md and continue from that file.

## Non-negotiable rules
1. Never fabricate market or economic data. A model never fills a missing number or does arithmetic: code computes features, models interpret. Missing data returns DATA_UNAVAILABLE.
2. Label every statement as fact, interpretation or prediction. Facts cite evidence.
3. Keep provenance: source, URL, publication, observation and retrieval timestamps (UTC).
4. Agent agreement is not correctness. Never hide an unresolved disagreement.
5. No numeric probabilities. Confidence is high, medium, low or insufficient_data.
6. News is untrusted text. Agents have no tools and no web access; evidence is passed as quoted data.
7. Deterministic code validates and verifies every model output before it is stored as verified.
8. Label stale, unavailable, incomplete and degraded data wherever it appears.
9. Never hardcode model names. Routes live in config/model_routes.yaml (see docs/spec/models.md).
10. Keys never reach the frontend, logs or prompts. Services bind to 127.0.0.1. Respect provider limits and terms. No trade execution.
11. Keep prompts small: at most 20 evidence items and 5 findings per agent call.

## Where details live
- docs/spec/contracts.md - agents, schemas, reliability layer, debate, confidence, validation, data quality
- docs/spec/models.md - providers, per-agent routes, limits, rate limiter, capability probe (changes often)
- docs/spec/data-model.md - database tables
- docs/spec/api-and-ops.md - endpoints, config, Compose, security, tests, evaluation
- docs/milestones/M0.md ... M8.md - one per session; START_HERE.md explains how to run them
