"""Specialist responses to contrarian challenges."""

from __future__ import annotations

from pathlib import Path

from app.agents.base import BaseAgent
from app.agents.context import AgentContext, render_context
from app.schemas.debate import ResponseOutput, ResponseReport

PROMPTS_DIR = Path(__file__).parent / "prompts"


class ChallengeResponder(BaseAgent):
    """Answers challenges on the route of the specialist that owns the asset."""

    prompt_version = "v1"
    temperature = 0.1
    output_model = ResponseOutput
    report_model = ResponseReport

    def __init__(self, router, *, specialist_key: str, recorder=None) -> None:
        super().__init__(router, recorder=recorder)
        self.key = specialist_key

    def system_prompt(self) -> str:
        return (PROMPTS_DIR / "debate_response.txt").read_text(encoding="utf-8")

    def user_message(self, context: AgentContext) -> str:
        return render_context(
            context,
            "Respond to every challenge. Rebut with evidence (cite aliases), accept and "
            "revise, document a limitation, or state that data is missing. Never claim a "
            "resolution you cannot support.",
        )
