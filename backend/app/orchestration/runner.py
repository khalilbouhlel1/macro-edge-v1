"""Run the graph with a checkpointer."""

from __future__ import annotations

from contextlib import asynccontextmanager
from uuid import UUID

from app.orchestration.deps import GraphDeps
from app.orchestration.graph import build_graph
from app.orchestration.state import MacroState, initial_state


async def run_analysis(
    run_id: UUID,
    *,
    assets: list[str],
    horizons: list[str],
    deps: GraphDeps,
    checkpointer,
    resume: bool = False,
) -> MacroState:
    graph = build_graph(deps).compile(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": str(run_id)}}
    payload = None if resume else initial_state(str(run_id), assets, horizons)
    return await graph.ainvoke(payload, config=config)


@asynccontextmanager
async def postgres_checkpointer(database_url: str):
    """Postgres checkpointer. Lazy import: psycopg may be unavailable on a host."""
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    sync_url = database_url.replace("postgresql+asyncpg://", "postgresql://")
    async with AsyncPostgresSaver.from_conn_string(sync_url) as saver:
        await saver.setup()
        yield saver
