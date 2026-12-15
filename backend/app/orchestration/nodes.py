"""Graph nodes as independent functions: (state, deps) -> state updates."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict, replace
from uuid import UUID

from app.agents.base import AgentFailure
from app.agents.context import AgentContext, EvidenceView
from app.agents.contrarian import ContrarianAgent
from app.agents.responder import ChallengeResponder
from app.agents.shared import SHARED_AGENTS
from app.agents.specialists import SPECIALISTS
from app.agents.strategist import ChiefStrategistAgent, StrategistResult
from app.evidence.aliases import alias_for_index
from app.evidence.ranking import rank_evidence
from app.orchestration.deps import GraphDeps
from app.orchestration.state import MacroState, evidence_to_state, evidence_views
from app.schemas.agent import AgentReport, SpecialistReport
from app.schemas.assessment import StrategistOutput, StrategistReport
from app.schemas.debate import Challenge, open_challenges, resolution_state
from app.validation.caps import CapInputs
from app.verifier.checks import verify_report
from app.verifier.final import FinalContext, validate_final

logger = logging.getLogger(__name__)

ASSET_TO_SPECIALIST = {asset: agent for agent in SPECIALISTS for asset in agent.assets}


def _run_id(state: MacroState) -> UUID:
    return UUID(state["run_id"])


def _aliases(state: MacroState) -> dict[str, str]:
    return state.get("aliases", {})


def _merge_unique(*groups: list[dict], key: str) -> list[dict]:
    seen: set = set()
    merged: list[dict] = []
    for group in groups:
        for item in group:
            if item[key] in seen:
                continue
            seen.add(item[key])
            merged.append(item)
    return merged


def _dedupe(values) -> list[str]:  # type: ignore[no-untyped-def]
    return list(dict.fromkeys(values))


def _degraded_update(state: MacroState, deps: GraphDeps) -> dict:
    reasons = _dedupe([*state.get("degraded_reasons", []), *deps.degraded_reasons])
    return {
        "degraded": bool(reasons) or state.get("degraded", False),
        "degraded_reasons": reasons,
    }


def _rank_and_alias(state: MacroState, views: list[EvidenceView]) -> dict:
    ranked = rank_evidence(views)
    aliased = [
        replace(view, alias=alias_for_index(index)) for index, view in enumerate(ranked, start=1)
    ]
    warnings = list(state.get("warnings", []))
    labeled = [view.alias for view in aliased if view.quality != "valid"]
    if labeled:
        warnings.append(f"Non-valid evidence kept and labeled: {', '.join(labeled)}")
    if not aliased:
        warnings.append("No evidence available: agents must report insufficient data")
    return {
        "evidence": evidence_to_state(aliased),
        "aliases": {view.alias: view.statement for view in aliased},
        "warnings": _dedupe(warnings),
    }


async def ingest(state: MacroState, deps: GraphDeps) -> dict:
    views = await deps.evidence_loader()
    return {"evidence": evidence_to_state(views), "status": "running"}


async def validate(state: MacroState, deps: GraphDeps) -> dict:
    return _rank_and_alias(state, evidence_views(state))


async def features(state: MacroState, deps: GraphDeps) -> dict:
    if deps.feature_builder is None:
        return {}
    await deps.feature_builder()
    return _rank_and_alias(state, await deps.evidence_loader())


def _shared_context(state: MacroState, deps: GraphDeps) -> AgentContext:
    factors = tuple(
        dict.fromkeys(f for asset in state["assets"] for f in deps.factors_by_asset.get(asset, ()))
    )
    critical = tuple(
        dict.fromkeys(f for asset in state["assets"] for f in deps.critical_by_asset.get(asset, ()))
    )
    return AgentContext(
        assets=tuple(state["assets"]),
        horizons=tuple(state["horizons"]),
        evidence=tuple(evidence_views(state)),
        factors=factors,
        critical_factors=critical,
    )


def _asset_context(state: MacroState, deps: GraphDeps, asset: str) -> AgentContext:
    return AgentContext(
        assets=(asset,),
        horizons=tuple(state["horizons"]),
        evidence=tuple(evidence_views(state)),
        factors=deps.factors_by_asset.get(asset, ()),
        critical_factors=deps.critical_by_asset.get(asset, ()),
    )


async def shared_agents(state: MacroState, deps: GraphDeps) -> dict:
    context = _shared_context(state, deps)
    agents = [agent_class(deps.router, recorder=deps.recorder) for agent_class in SHARED_AGENTS]
    results = await asyncio.gather(*(agent.run(context, run_id=_run_id(state)) for agent in agents))
    reports = [
        result.model_dump(mode="json") for result in results if isinstance(result, AgentReport)
    ]
    failures = [asdict(result) for result in results if isinstance(result, AgentFailure)]
    return {
        "shared_reports": reports,
        "failures": [*state.get("failures", []), *failures],
        **_degraded_update(state, deps),
    }


async def specialists(state: MacroState, deps: GraphDeps) -> dict:
    jobs = []
    for asset in state["assets"]:
        agent_class = ASSET_TO_SPECIALIST.get(asset)
        if agent_class is None:
            continue
        agent = agent_class(deps.router, asset=asset, recorder=deps.recorder)
        jobs.append(agent.run(_asset_context(state, deps, asset), run_id=_run_id(state)))
    results = await asyncio.gather(*jobs)

    reports = [
        result.model_dump(mode="json") for result in results if isinstance(result, SpecialistReport)
    ]
    failures = [asdict(result) for result in results if isinstance(result, AgentFailure)]
    warnings = list(state.get("warnings", []))
    warnings.extend(f"{failure['agent_key']} failed: {failure['error']}" for failure in failures)
    return {
        "specialist_reports": reports,
        "failures": [*state.get("failures", []), *failures],
        "warnings": _dedupe(warnings),
        **_degraded_update(state, deps),
    }


async def verify(state: MacroState, deps: GraphDeps) -> dict:
    aliases = _aliases(state)
    findings: list[dict] = []
    warnings = list(state.get("warnings", []))
    for payload in state.get("specialist_reports", []):
        report = SpecialistReport.model_validate(payload)
        asset = report.assessments[0].asset if report.assessments else None
        issues = verify_report(
            report,
            evidence_by_alias=aliases,
            required_factors=deps.factors_by_asset.get(asset, ()),
            critical_factors=deps.critical_by_asset.get(asset, ()),
        )
        notes_by_finding: dict[str, list[str]] = {}
        for issue in issues:
            if issue.finding_id:
                notes_by_finding.setdefault(issue.finding_id, []).append(issue.message)
            else:
                warnings.append(issue.message)
        for finding in report.findings:
            notes = notes_by_finding.get(finding.finding_id, [])
            findings.append(
                {
                    "finding_id": f"{report.agent_key}:{finding.finding_id}",
                    "agent_id": finding.finding_id,
                    "agent_key": report.agent_key,
                    "asset": finding.asset or asset,
                    "statement": finding.statement,
                    "statement_type": str(finding.statement_type),
                    "direction": str(finding.direction),
                    "confidence": str(finding.confidence) if finding.confidence else None,
                    "importance": finding.importance,
                    "evidence": [reference.alias for reference in finding.evidence],
                    "verification_status": "rejected" if notes else "verified",
                    "verifier_notes": notes,
                }
            )
    findings = await deps.findings_persister(findings)
    rejected = [
        finding["finding_id"]
        for finding in findings
        if finding["verification_status"] != "verified"
    ]
    if rejected:
        warnings.append(f"Findings rejected by the verifier: {', '.join(rejected)}")
    return {"findings": findings, "warnings": _dedupe(warnings)}


async def contrarian(state: MacroState, deps: GraphDeps) -> dict:
    round_number = state.get("debate_round", 0) + 1
    findings = state.get("findings", [])
    aliases = _aliases(state)
    assets = [asset for asset in state["assets"] if asset in ASSET_TO_SPECIALIST]

    async def challenge_for(asset: str):
        context = replace(
            _asset_context(state, deps, asset),
            findings=tuple(f for f in findings if f.get("asset") in (asset, None)),
        )
        agent = ContrarianAgent(deps.router, recorder=deps.recorder)
        return asset, await agent.challenge(context, run_id=_run_id(state))

    results = await asyncio.gather(*(challenge_for(asset) for asset in assets))

    challenges: list[dict] = []
    failures: list[dict] = []
    warnings = list(state.get("warnings", []))
    known_targets = {finding["finding_id"] for finding in findings}
    for asset, result in results:
        if isinstance(result, AgentFailure):
            failures.append(asdict(result))
            warnings.append(f"Contrarian failed for {asset}: {result.error}")
            continue
        accepted = []
        for challenge in result.challenges:
            if challenge.asset != asset:
                warnings.append(
                    f"Challenge {challenge.challenge_id} for {challenge.asset} ignored in {asset}"
                )
                continue
            if challenge.target_finding not in known_targets:
                warnings.append(
                    f"Challenge {challenge.challenge_id} targets unknown finding "
                    f"{challenge.target_finding}"
                )
                continue
            unknown = [alias for alias in challenge.evidence if alias not in aliases]
            if unknown:
                warnings.append(
                    f"Challenge {challenge.challenge_id} cites unknown aliases {unknown}"
                )
                continue
            accepted.append(challenge)
        if not accepted:
            target = next(
                (f["finding_id"] for f in findings if f.get("asset") == asset),
                findings[0]["finding_id"] if findings else "none",
            )
            accepted.append(
                Challenge(
                    challenge_id=f"auto_{asset}_{round_number}",
                    asset=asset,
                    target_finding=target,
                    severity="low",
                    claim="No contradiction found by the contrarian; recorded explicitly.",
                    evidence=[],
                    required_action="Confirm the assessment stands.",
                )
            )
            warnings.append(
                f"No contradiction found for {asset}: recorded an explicit low-severity challenge"
            )
        for challenge in accepted:
            data = challenge.model_dump(mode="json")
            data["challenge_id"] = f"r{round_number}_{challenge.challenge_id}"
            data["debate_round"] = round_number
            challenges.append(data)

    return {
        "debate_round": round_number,
        "round_challenges": challenges,
        "challenges": [*state.get("challenges", []), *challenges],
        "failures": [*state.get("failures", []), *failures],
        "warnings": _dedupe(warnings),
        **_degraded_update(state, deps),
    }


async def responses(state: MacroState, deps: GraphDeps) -> dict:
    round_challenges = state.get("round_challenges", [])
    round_number = state.get("debate_round", 0)
    if not round_challenges:
        return {}
    by_asset: dict[str, list[dict]] = {}
    for challenge in round_challenges:
        by_asset.setdefault(challenge["asset"], []).append(challenge)

    async def respond(asset: str, challenges: list[dict]):
        specialist = ASSET_TO_SPECIALIST.get(asset)
        responder = ChallengeResponder(
            deps.router,
            specialist_key=specialist.key if specialist else "economic_data",
            recorder=deps.recorder,
        )
        context = replace(_asset_context(state, deps, asset), challenges=tuple(challenges))
        return asset, challenges, await responder.run(context, run_id=_run_id(state))

    results = await asyncio.gather(*(respond(asset, items) for asset, items in by_asset.items()))

    responses: list[dict] = []
    warnings = list(state.get("warnings", []))
    for asset, challenges, result in results:
        if isinstance(result, AgentFailure):
            warnings.append(f"Responder failed for {asset}: {result.error}")
            continue
        challenge_ids = {challenge["challenge_id"] for challenge in challenges}
        for response in result.responses:
            if response.challenge_id not in challenge_ids:
                warnings.append(f"Response for unknown challenge {response.challenge_id} ignored")
                continue
            data = response.model_dump(mode="json")
            data["resolution_state"] = resolution_state(response)
            data["debate_round"] = round_number
            data["asset"] = asset
            responses.append(data)

    await deps.debate_persister(round_number, round_challenges, responses)
    return {
        "responses": [*state.get("responses", []), *responses],
        "warnings": _dedupe(warnings),
    }


def debate_router(state: MacroState, deps: GraphDeps) -> dict:
    round_number = state.get("debate_round", 0)
    round_responses = [
        response
        for response in state.get("responses", [])
        if response.get("debate_round") == round_number
    ]
    still_open = open_challenges(state.get("round_challenges", []), round_responses)
    unresolved = _merge_unique(
        state.get("unresolved_disagreements", []), still_open, key="challenge_id"
    )
    if still_open and round_number < deps.settings.max_debate_rounds:
        return {"router_next": "contrarian", "unresolved_disagreements": unresolved}
    return {
        "router_next": "end",
        "unresolved_disagreements": unresolved,
        "status": "completed",
    }


def _unresolved_by_key(state: MacroState) -> dict[tuple[str, str], list[str]]:
    by_key: dict[tuple[str, str], list[str]] = {}
    for challenge in state.get("unresolved_disagreements", []):
        for horizon in state["horizons"]:
            by_key.setdefault((challenge["asset"], horizon), []).append(challenge["challenge_id"])
    return {key: sorted(values) for key, values in by_key.items()}


def _cap_inputs(
    state: MacroState, deps: GraphDeps, output: StrategistOutput
) -> dict[tuple[str, str], CapInputs]:
    views = evidence_views(state)
    source_count = len({view.source for view in views})
    any_non_valid = any(view.quality != "valid" for view in views)
    high_open = any(
        challenge.get("severity") == "high"
        for challenge in state.get("unresolved_disagreements", [])
    )
    disagreeing = set(state.get("sample_disagreements", []))
    inputs: dict[tuple[str, str], CapInputs] = {}
    for assessment in output.assessments:
        key = (assessment.asset, str(assessment.horizon))
        critical = deps.critical_by_asset.get(assessment.asset, ())
        missing = [
            check.factor
            for check in assessment.factor_checks
            if check.status == "missing" and check.factor in critical
        ]
        inputs[key] = CapInputs(
            critical_data_missing_or_stale=any_non_valid,
            missing_critical_factors=len(missing),
            critical_factor_count=len(critical),
            run_degraded=bool(state.get("degraded", False)),
            open_high_challenge=high_open,
            single_source_claim=source_count < 2,
            samples_disagree=f"{key[0]}:{key[1]}" in disagreeing,
            independent_sources=source_count,
        )
    return inputs


def _strategist_context(state: MacroState, deps: GraphDeps) -> AgentContext:
    return replace(
        _shared_context(state, deps),
        findings=tuple(state.get("findings", [])),
        challenges=tuple(state.get("challenges", [])),
        responses=tuple(state.get("responses", [])),
    )


async def _strategist_attempt(
    state: MacroState, deps: GraphDeps, *, feedback: tuple[str, ...] = ()
) -> StrategistResult | AgentFailure:
    agent = ChiefStrategistAgent(deps.router, recorder=deps.recorder)
    return await agent.run_sampled(
        _strategist_context(state, deps), run_id=_run_id(state), feedback=feedback
    )


def _final_context(state: MacroState, deps: GraphDeps, output: StrategistOutput) -> FinalContext:
    return FinalContext(
        evidence_by_alias=_aliases(state),
        findings=tuple(state.get("findings", [])),
        unresolved_by_key=_unresolved_by_key(state),
        cap_inputs_by_key=_cap_inputs(state, deps, output),
        assets=tuple(state["assets"]),
        horizons=tuple(state["horizons"]),
    )


async def strategist(state: MacroState, deps: GraphDeps) -> dict:
    result = await _strategist_attempt(state, deps)
    if isinstance(result, AgentFailure):
        return {
            "failures": [*state.get("failures", []), asdict(result)],
            "warnings": _dedupe(
                [*state.get("warnings", []), f"Chief strategist failed: {result.error}"]
            ),
            "status": "partial",
            **_degraded_update(state, deps),
        }
    return {
        "strategist_output": result.report.model_dump(mode="json"),
        "sample_disagreements": [
            f"{asset}:{horizon}" for asset, horizon in sorted(result.sample_disagreements)
        ],
        **_degraded_update(state, deps),
    }


async def final_validation(state: MacroState, deps: GraphDeps) -> dict:
    output = StrategistReport.model_validate(state["strategist_output"])
    errors = validate_final(output.assessments, _final_context(state, deps, output))
    if not errors:
        return {"validation_errors": [], "status": "validated"}

    feedback = tuple(f"rule {error.rule} ({error.code}): {error.message}" for error in errors)
    retry = await _strategist_attempt(state, deps, feedback=feedback)
    if isinstance(retry, AgentFailure):
        return {
            "validation_errors": [asdict(error) for error in errors],
            "status": "insufficient_data",
            "warnings": _dedupe(
                [
                    *state.get("warnings", []),
                    f"Final validation regeneration failed: {retry.error}",
                ]
            ),
        }
    output = retry.report
    errors = validate_final(output.assessments, _final_context(state, deps, output))
    if errors:
        return {
            "strategist_output": output.model_dump(mode="json"),
            "validation_errors": [asdict(error) for error in errors],
            "status": "insufficient_data",
        }
    return {
        "strategist_output": output.model_dump(mode="json"),
        "validation_errors": [],
        "status": "validated",
    }


async def persist(state: MacroState, deps: GraphDeps) -> dict:
    if deps.assessment_persister is None:
        return {"status": "completed", "assessment_ids": []}
    errors = state.get("validation_errors", [])
    if "strategist_output" not in state or state.get("status") == "insufficient_data":
        reason = "Final validation failed" if errors else "The strategist produced no output"
        assessments = [
            {
                "asset": asset,
                "horizon": horizon,
                "direction": "insufficient_data",
                "confidence": "insufficient_data",
                "summary": f"{reason}; stored as insufficient_data.",
                "supporting_evidence": [],
                "contradictory_evidence": [],
                "unresolved_disagreements": [],
                "factor_checks": [],
                "scenarios": [],
            }
            for asset in state["assets"]
            for horizon in state["horizons"]
        ]
        ids = await deps.assessment_persister(state["run_id"], assessments, errors)
        return {"assessment_ids": ids, "status": "completed_with_warnings"}

    output = StrategistReport.model_validate(state["strategist_output"])
    ids = await deps.assessment_persister(
        state["run_id"],
        [assessment.model_dump(mode="json") for assessment in output.assessments],
        [],
    )
    return {"assessment_ids": ids, "status": "completed"}
