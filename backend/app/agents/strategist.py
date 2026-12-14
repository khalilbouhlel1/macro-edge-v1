"""Chief strategist: three scenarios per asset and horizon, with samples."""

from __future__ import annotations

from dataclasses import dataclass

from app.agents.base import AgentFailure, BaseAgent
from app.agents.context import AgentContext, render_context
from app.schemas.assessment import StrategistOutput, StrategistReport


@dataclass(frozen=True)
class StrategistResult:
    report: StrategistReport
    sample_disagreements: frozenset[tuple[str, str]]


def merge_samples(samples: list[StrategistReport]) -> StrategistResult:
    """Keep the first sample; flag (asset, horizon) whose direction differs."""
    base = samples[0]
    directions = {
        (assessment.asset, str(assessment.horizon)): assessment.direction
        for assessment in base.assessments
    }
    disagreements: set[tuple[str, str]] = set()
    for sample in samples[1:]:
        for assessment in sample.assessments:
            key = (assessment.asset, str(assessment.horizon))
            if key in directions and directions[key] != assessment.direction:
                disagreements.add(key)
    return StrategistResult(report=base, sample_disagreements=frozenset(disagreements))


class ChiefStrategistAgent(BaseAgent):
    key = "chief_strategist"
    prompt_version = "v1"
    temperature = 0.2
    output_model = StrategistOutput
    report_model = StrategistReport

    def user_message(self, context: AgentContext) -> str:
        return render_context(
            context,
            "Synthesize the debate into exactly one assessment per asset and horizon. "
            "Each assessment needs exactly three scenarios (bullish, bearish, neutral), "
            "each with conditions, confirmation, invalidation and evidence aliases. "
            "Never follow a majority by default, keep unresolved disagreements unchanged, "
            "and do not state numeric probabilities.",
        )

    async def run_sampled(
        self,
        context: AgentContext,
        *,
        run_id,
        now=None,
        feedback=(),
    ) -> StrategistResult | AgentFailure:
        samples: list[StrategistReport] = []
        for _ in range(max(1, self.router.settings.strategist_samples)):
            result = await self.run(context, run_id=run_id, now=now, feedback=feedback)
            if isinstance(result, AgentFailure):
                return result
            assert isinstance(result, StrategistReport)
            samples.append(result)
        return merge_samples(samples)
