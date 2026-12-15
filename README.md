# MACRO EDGE AI

Macro-intelligence research aid for FX, metals and crypto. It ingests free
economic, central-bank, news and market data, keeps it as sourced evidence and
runs a multi-agent analysis with a mandatory contrarian debate, producing
bullish, bearish and neutral scenarios per asset and horizon.

**Research aid, not financial advice.** No trading, no numeric probabilities.

## Install

Requirements: Docker Desktop (for Postgres, Redis and the full stack), `uv`
(Python 3.12+), Node 24 and npm.

```sh
git clone <your repo>
cd macro-edge-v1
cp .env.example .env
uv sync --directory backend
cd frontend && npm install && cd ..
```

## Get free keys

Create free API keys with the providers you want (Groq, OpenRouter, Google AI
Studio, Mistral, Cloudflare Workers AI, NVIDIA NIM) and put them in `.env`
(`GROQ_API_KEY=...`). A provider is disabled when its key is empty. Data
providers: `FRED_API_KEY` for FRED (other sources need no key).

Only public data goes into prompts, and keys never reach the frontend, logs or
prompts. Check each provider's terms: free tiers may be used for product
improvement (see PROJECT_MAP.md).

## Fill model_routes.yaml

`config/model_routes.yaml` holds provider base URLs, model ids and the ordered
route list per agent. Model ids must be copied from each provider's `/models`
endpoint - never guessed. Add rate limits from your provider dashboard when
known; leave a limit out if you do not know it.

The backend refuses to start while an enabled provider still has a `FILL`.

## Run

```sh
docker compose up -d --build
```

Services: postgres, redis, migrate (migrations + seed), backend, worker,
scheduler, frontend. Ports bind to 127.0.0.1: frontend http://localhost:3000,
API docs http://localhost:8000/docs. The worker and scheduler run the
ingestion and analysis jobs (beat schedule in `backend/app/jobs/celery_app.py`).

Without Docker:

```sh
uv run --directory backend uvicorn app.main:create_app --factory --reload
cd frontend && npm run dev
```

## Backup and restore

```sh
scripts/backup.sh                                     # -> backups/macro_edge-<timestamp>.dump
scripts/restore.sh backups/macro_edge-<timestamp>.dump # WARNING: --clean drops existing objects
```

Or by hand:

```sh
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > backup.dump
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backup.dump
```

## Add a provider

1. Add the provider (base URL, key env var name, limits) to `config/model_routes.yaml`.
2. Put the key in `.env` under that env var name.
3. Add routes that use it to the agents you want.
4. Run the capability probe: `docker compose exec backend python -m app.llm.probe`
   (records which models exist and whether schema/JSON output works).

No code change is needed for OpenAI-compatible providers.

## Tests

```sh
# backend: host pytest can be blocked by Windows application control; Docker always works
docker compose run --rm -v "$($PWD.Path)/backend:/workspace" -w /workspace \
  -e TEST_DATABASE_URL=postgresql+asyncpg://macro_edge:macro_edge_dev@postgres:5432/macro_edge_test \
  backend sh -c "uv sync --frozen --dev -q --project /app && /app/.venv/bin/python -m pytest -q"

cd frontend && npm test
uv run --directory backend python -m evaluation.harness
```

## Docs

- `AGENTS.md` - project rules
- `docs/spec/` - contracts, data model, models, API and ops
- `docs/milestones/` - the build plan
- `docs/PROJECT_MAP.md` - current state and decisions (read first in a new session)
- `START_HERE.md` - how the milestone sessions work
