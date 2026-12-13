# MACRO EDGE AI

Macro-intelligence research aid for FX, metals and crypto. It ingests free
economic, central-bank, news and market data, keeps it as sourced evidence and
runs a multi-agent analysis with a mandatory contrarian debate, producing
bullish, bearish and neutral scenarios per asset and horizon.

**Research aid, not financial advice.** No trading, no numeric probabilities.

## Layout

- `backend/` - FastAPI app, SQLAlchemy + Alembic, Celery jobs (`app/`)
- `frontend/` - Next.js app
- `config/model_routes.yaml` - per-agent model routes (no secrets, only env var names)
- `docs/spec/` - contracts, data model, models, API and ops
- `docs/milestones/` - the build plan, one file per milestone
- `docs/PROJECT_MAP.md` - current state and decisions (read this first in a new session)

## Local development

```sh
cp .env.example .env            # fill values; never commit .env
uv sync --directory backend    # backend deps
npm install                    # frontend deps (run inside frontend/)
```

Run the API (needs Postgres and Redis reachable through `.env`):

```sh
uv run --directory backend uvicorn app.main:app --reload
uv run --directory backend alembic upgrade head
uv run --directory backend python -m app.seed
```

Run the frontend:

```sh
cd frontend && npm run dev
```

## Tests

```sh
uv run --directory backend pytest   # integration tests need TEST_DATABASE_URL
cd frontend && npm test
```

## Compose

```sh
docker compose up --build
```

Services: postgres, redis, migrate (migrations + seed), backend, worker,
scheduler, frontend. Ports bind to 127.0.0.1 only.

## Configuration

Settings come from `.env` plus `config/model_routes.yaml`, validated at startup.
A missing required variable stops startup with a clear message. A provider is
enabled only when its API key is set; an enabled provider must have no `FILL`
left in its routes. Keys never reach the frontend, logs or prompts.
