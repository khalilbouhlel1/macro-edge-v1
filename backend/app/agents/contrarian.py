"""The contrarian agent: challenges every preliminary assessment."""

from __future__ import annotations

from app.agents.base import AgentFailure, BaseAgent
from app.agents.context import AgentContext, render_context
from app.schemas.debate import ContrarianOutput, ContrarianReport


class ContrarianAgent(BaseAgent):
    key = "risk_contrarian"
    prompt_version = "v1"
    temperature = 0.2
    output_model = ContrarianOutput
    report_model = ContrarianReport

    def user_message(self, context: AgentContext) -> str:
        return render_context(
            context,
            "Challenge the preliminary assessments below. For each asset, attack the weakest "
            "point: a claim without enough evidence, a factor ignored, or a direction the "
            "evidence does not support. Cite evidence aliases for every challenge.",
        )

    async def challenge(
        self, context: AgentContext, *, run_id, now=None
    ) -> ContrarianReport | AgentFailure:
        result = await self.run(context, run_id=run_id, now=now)
        return result
