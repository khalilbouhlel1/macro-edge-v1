"""Asset specialists: one asset each, one preliminary assessment per horizon.

Every report is verified deterministically; one regeneration is allowed with
the verifier's error list. A specialist that still fails reports
insufficient_data for its own asset only.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import ClassVar
from uuid import UUID

from app.agents.base import AgentFailure, AgentResult, BaseAgent
from app.agents.context import AgentContext, render_context
from app.schemas.agent import AgentReport, SpecialistOutput, SpecialistReport
from app.verifier.checks import VerificationIssue, verify_assessments, verify_report
from app.verifier.second_pass import SecondPassVerifier


class SpecialistAgent(BaseAgent):
    assets: ClassVar[tuple[str, ...]]
    output_model = SpecialistOutput
    report_model = SpecialistReport

    def __init__(self, router, *, asset: str | None = None, recorder=None) -> None:
        super().__init__(router, recorder=recorder)
        self.asset = asset or self.assets[0]

    def user_message(self, context: AgentContext) -> str:
        return render_context(
            context,
            f"Analyze {self.asset} for every horizon and return a preliminary assessment "
            "for each one.",
        )

    def evidence_by_alias(self, context: AgentContext) -> dict[str, str]:
        return {view.alias: view.statement for view in context.evidence}

    def verify(self, report: AgentReport, context: AgentContext) -> list[VerificationIssue]:
        assert isinstance(report, SpecialistReport)
        issues = verify_report(
            report,
            evidence_by_alias=self.evidence_by_alias(context),
            required_factors=context.factors,
            critical_factors=context.critical_factors,
        )
        issues.extend(verify_assessments(report, asset=self.asset, horizons=context.horizons))
        return issues

    async def second_pass(
        self, report: AgentReport, context: AgentContext
    ) -> list[VerificationIssue]:
        if not self.router.settings.verifier_second_pass:
            return []
        author_provider = self.last_route.provider if self.last_route else None
        return await SecondPassVerifier(self.router).review(
            report.findings,
            self.evidence_by_alias(context),
            author_provider=author_provider,
        )

    async def run(
        self, context: AgentContext, *, run_id: UUID, now: datetime | None = None
    ) -> AgentResult:
        first = await super().run(context, run_id=run_id, now=now)
        if isinstance(first, AgentFailure):
            return replace(first, assets=(self.asset,))

        issues = self.verify(first, context)
        issues.extend(await self.second_pass(first, context))
        if not issues:
            return first

        regenerated = await super().run(
            context,
            run_id=run_id,
            now=now,
            feedback=tuple(issue.message for issue in issues),
        )
        if isinstance(regenerated, AgentFailure):
            return replace(regenerated, assets=(self.asset,))
        remaining = self.verify(regenerated, context)
        if remaining:
            return AgentFailure(
                agent_key=self.key,
                error="verification failed after regeneration: "
                + "; ".join(issue.message for issue in remaining),
                status="insufficient_data",
                assets=(self.asset,),
            )
        return regenerated


class ForexSpecialist(SpecialistAgent):
    key = "forex_specialist"
    assets = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD")
    prompt_version = "v1"
    temperature = 0.1


class GoldSpecialist(SpecialistAgent):
    key = "gold_specialist"
    assets = ("XAUUSD", "XAGUSD")
    prompt_version = "v1"
    temperature = 0.1


class CryptoSpecialist(SpecialistAgent):
    key = "crypto_specialist"
    assets = ("BTCUSD", "ETHUSD", "SOLUSD")
    prompt_version = "v1"
    temperature = 0.1


SPECIALISTS: tuple[type[SpecialistAgent], ...] = (
    ForexSpecialist,
    GoldSpecialist,
    CryptoSpecialist,
)
