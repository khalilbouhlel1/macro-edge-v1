"""The analysis graph: ingest -> validate -> features -> shared -> specialists
-> verify -> contrarian <-> responses (max 2 rounds) -> end.

Agents inside each node run concurrently with asyncio.gather; a node is one
checkpointed superstep.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.orchestration.deps import GraphDeps
from app.orchestration.nodes import (
    contrarian,
    debate_router,
    features,
    final_validation,
    ingest,
    persist,
    responses,
    shared_agents,
    specialists,
    strategist,
    validate,
    verify,
)
from app.orchestration.state import MacroState


def build_graph(deps: GraphDeps) -> StateGraph:
    graph = StateGraph(MacroState)

    async def _ingest(state: MacroState) -> dict:
        return await ingest(state, deps)

    async def _validate(state: MacroState) -> dict:
        return await validate(state, deps)

    async def _features(state: MacroState) -> dict:
        return await features(state, deps)

    async def _shared_agents(state: MacroState) -> dict:
        return await shared_agents(state, deps)

    async def _specialists(state: MacroState) -> dict:
        return await specialists(state, deps)

    async def _verify(state: MacroState) -> dict:
        return await verify(state, deps)

    async def _contrarian(state: MacroState) -> dict:
        return await contrarian(state, deps)

    async def _responses(state: MacroState) -> dict:
        return await responses(state, deps)

    def _debate_router(state: MacroState) -> dict:
        return debate_router(state, deps)

    async def _strategist(state: MacroState) -> dict:
        return await strategist(state, deps)

    async def _final_validation(state: MacroState) -> dict:
        return await final_validation(state, deps)

    async def _persist(state: MacroState) -> dict:
        return await persist(state, deps)

    graph.add_node("ingest", _ingest)
    graph.add_node("validate", _validate)
    graph.add_node("features", _features)
    graph.add_node("shared_agents", _shared_agents)
    graph.add_node("specialists", _specialists)
    graph.add_node("verify", _verify)
    graph.add_node("contrarian", _contrarian)
    graph.add_node("responses", _responses)
    graph.add_node("debate_router", _debate_router)
    graph.add_node("strategist", _strategist)
    graph.add_node("final_validation", _final_validation)
    graph.add_node("persist", _persist)

    graph.add_edge(START, "ingest")
    graph.add_edge("ingest", "validate")
    graph.add_edge("validate", "features")
    graph.add_edge("features", "shared_agents")
    graph.add_edge("shared_agents", "specialists")
    graph.add_edge("specialists", "verify")
    graph.add_edge("verify", "contrarian")
    graph.add_edge("contrarian", "responses")
    graph.add_edge("responses", "debate_router")
    graph.add_conditional_edges(
        "debate_router",
        lambda state: state.get("router_next", "end"),
        {"contrarian": "contrarian", "end": "strategist"},
    )
    graph.add_edge("strategist", "final_validation")
    graph.add_edge("final_validation", "persist")
    graph.add_edge("persist", END)
    return graph
