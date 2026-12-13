# API, config, deployment, security, tests, evaluation

## API (/api/v1)
Pydantic request and response models on every endpoint. Cursor pagination with `limit`. One JSON error shape (code, message). CORS only FRONTEND_URL. Frontend types are generated from the OpenAPI schema in CI.
- GET /dashboard: latest assessments, run status, key events and news, freshness and provider-health warnings
- GET /assets; GET /assets/{symbol}/analysis; GET /assets/{symbol}/history
- POST /analysis/run {assets, horizons, trigger_type}: validate, idempotency check, enqueue, return 202 with analysis_id. Never run the workflow inside the request.
- GET /analysis/{id}: status, completed and failed agents, debate round, warnings, degraded reasons, final assessment
- GET /analysis/{id}/agents; GET /analysis/{id}/debate
- GET /evidence/{id}: statement, source, URL, timestamps, verification status, related findings
- GET /news (asset, importance, from, to, limit); GET /calendar (currency, importance, from, to)
- GET /providers: routes per agent, probe results, remaining quota estimates
- GET /health (liveness); GET /ready (database, Redis, at least one working route for every agent)
Status updates by polling in MVP. SSE later through Redis pub/sub.

## Config (.env plus config/model_routes.yaml, validated at startup)
Required missing: exit with a clear message. Optional provider key missing: disable that provider and record why. `.env.example` has placeholders only; `.env` is git-ignored.
Groups: app (env, debug, host, port, FRONTEND_URL, log level); DATABASE_URL, REDIS_URL; MODEL_ROUTES_PATH; one API key variable per LLM provider and per data provider; refresh minutes (news, calendar, market); FULL_ANALYSIS_HOURS (default 12); MAX_DEBATE_ROUNDS, STRATEGIST_SAMPLES (default 1), VERIFIER_SECOND_PASS (default false), DEFAULT_HORIZONS, SUPPORTED_ASSETS, per-run call and token budgets; NEXT_PUBLIC_API_URL (browser) and API_INTERNAL_URL (server-side inside Compose). No secret reaches the frontend.

## Compose
Services: postgres, redis, migrate (one-shot: alembic upgrade + seed), backend, worker, scheduler (celery beat), frontend. No model server.
- Published ports bind to 127.0.0.1.
- Credentials interpolated from .env, never repeated in the Compose file.
- Health check on every long-running service; backend and worker wait for migrate to succeed.
- Production override: restart policies, resource limits, no published database port.

## Security and reliability
- Optional API_TOKEN guards state-changing endpoints; mandatory with real auth before any non-local exposure.
- Logs redact keys and never hold full raw payloads or full prompts. CI runs pip-audit and npm audit and fails on high severity.
- Provider timeouts, exponential backoff, rate limiter, circuit breaker. Celery time limits and late ack; idempotency key prevents duplicate results.
- No failure path fabricates data: DATA_UNAVAILABLE, a named alternative source, or a labeled degraded run.

## Logging and tracing
Structured JSON through a non-blocking queue handler. Levels DEBUG (dev only), INFO, WARNING, ERROR. Every run log line carries run_id; agent and model calls add agent_key, provider, model, tokens, latency. Run detail reports calls, tokens, latency, fallbacks. Optional: Langfuse (self-hostable) or Arize Phoenix for prompt and output traces; check current free-tier terms, keep it behind a config flag.

## Tests (every milestone ships its own; CI blocks merges)
- Unit: validators, dedupe, vintage, features, verifier checks, caps, router, alias mapping, final validator, rate limiter.
- Providers: recorded HTTP fixtures plus injected timeout, 429, malformed responses.
- LLM client: fake client replaying recorded outputs incl. malformed JSON, missing fields, invented aliases, reasoning text before JSON; capability probe against recorded `/models` and schema responses.
- Orchestration: full graph on the fake client; max 2 rounds, failed agents, fallback routes, resume, duplicate refusal.
- API: every endpoint, error shape, pagination, idempotency. Frontend: component tests per page.
- Integration: one end-to-end run on the 3 MVP assets against Compose with recorded data.
Every page shows a "research aid, not financial advice" notice.

## Evaluation harness (grows from M6; CI gate on prompt or route changes)
Golden set of 20 to 30 dated cases built only from data available at that date (no look-ahead). Replay through the real pipeline with recorded or live free models. Metrics: schema pass rate, citation validity, hallucinated-number rate (verifier), direction hit rate against realized outcomes, share of runs degraded. Fail CI when schema pass, citation validity or hallucinated-number rate regress. Use promptfoo or DeepEval only if it removes code; a pytest script is acceptable. Report hit rate by confidence level descriptively; make no accuracy or calibration claim until enough resolved assessments exist.
