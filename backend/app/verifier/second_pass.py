"""Optional second-pass verifier: a different provider judges each fact finding.

Behind VERIFIER_SECOND_PASS. Findings are sent in chunks of at most 5 (the
prompt cap); a verdict other than "supported" becomes a verification issue.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.llm.errors import LLMError
from app.llm.router import Router
from app.schemas.agent import AgentFinding, StatementType
from app.verifier.checks import VerificationIssue

logger = logging.getLogger(__name__)

FINDINGS_PER_CALL = 5

PROMPT = """You are an independent verifier. For each finding, decide whether the statement is fully
supported by the evidence text it cites. Answer supported, partial or unsupported.
Be strict: a number or a direction that the cited evidence does not show is unsupported.
Reply with JSON only:
{"verdicts": [{"finding_id": "...", "verdict": "supported|partial|unsupported", "reason": "..."}]}
"""


class VerifierVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_id: str
    verdict: Literal["supported", "partial", "unsupported"]
    reason: str


class VerifierOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdicts: list[VerifierVerdict]


class SecondPassVerifier:
    key = "verifier"

    def __init__(self, router: Router) -> None:
        self.router = router

    async def review(
        self,
        findings: Sequence[AgentFinding],
        evidence_by_alias: Mapping[str, str],
        *,
        author_provider: str | None,
    ) -> list[VerificationIssue]:
        fact_findings = [
            finding for finding in findings if finding.statement_type is StatementType.FACT
        ]
        issues: list[VerificationIssue] = []
        for start in range(0, len(fact_findings), FINDINGS_PER_CALL):
            chunk = fact_findings[start : start + FINDINGS_PER_CALL]
            blocks = []
            for finding in chunk:
                cited = "\n".join(
                    f"[{reference.alias}] {evidence_by_alias.get(reference.alias, '')}"
                    for reference in finding.evidence
                )
                blocks.append(
                    f'<finding id="{finding.finding_id}">\n'
                    f"Statement: {finding.statement}\n"
                    f"Cited evidence:\n{cited}\n"
                    "</finding>"
                )
            messages = [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": "\n\n".join(blocks)},
            ]
            try:
                result = await self.router.complete(
                    self.key,
                    messages,
                    temperature=0.0,
                    contract=VerifierOutput,
                    exclude_provider=author_provider,
                )
            except LLMError as error:
                logger.warning(
                    "second-pass verifier unavailable",
                    extra={"agent_key": self.key, "reason": str(error)},
                )
                return issues
            output = result.parsed
            assert isinstance(output, VerifierOutput)
            for verdict in output.verdicts:
                if verdict.verdict == "supported":
                    continue
                issues.append(
                    VerificationIssue(
                        f"second_pass_{verdict.verdict}",
                        f"Second-pass verifier marked {verdict.finding_id} "
                        f"{verdict.verdict}: {verdict.reason}",
                        verdict.finding_id,
                    )
                )
        return issues
