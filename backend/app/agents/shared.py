"""The four shared agents (they run once per analysis, in parallel)."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.agents.context import AgentContext, render_context


def _message(context: AgentContext, task: str) -> str:
    return render_context(context, task)


class NewsIntelligenceAgent(BaseAgent):
    key = "news_intelligence"
    prompt_version = "v1"
    temperature = 0.0

    def user_message(self, context: AgentContext) -> str:
        return _message(context, "Classify the news articles and summarize what matters.")


class EconomicDataAgent(BaseAgent):
    key = "economic_data"
    prompt_version = "v1"
    temperature = 0.0

    def user_message(self, context: AgentContext) -> str:
        return _message(context, "Interpret the economic releases and observations.")


class CentralBankAgent(BaseAgent):
    key = "central_bank"
    prompt_version = "v1"
    temperature = 0.1

    def user_message(self, context: AgentContext) -> str:
        return _message(
            context, "Read the central-bank statements and separate decisions from expectations."
        )


class MarketConditionsAgent(BaseAgent):
    key = "market_conditions"
    prompt_version = "v1"
    temperature = 0.0

    def user_message(self, context: AgentContext) -> str:
        return _message(context, "Describe market conditions and list missing indicators.")


SHARED_AGENTS: tuple[type[BaseAgent], ...] = (
    NewsIntelligenceAgent,
    EconomicDataAgent,
    CentralBankAgent,
    MarketConditionsAgent,
)
