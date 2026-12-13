# Contracts: agents, reliability, debate, confidence, validation

## Router (backend/app/llm/router.py), details in models.md
- Task types: classification, extraction, summarization, specialist_analysis, debate, final_synthesis. The agent's route list decides provider and model.
- Per call: timeout, max 2 retries, structured output, repair loop (max 2 attempts), fallback to the next route. Every fallback is recorded with its reason; never silent.
- Log provider, model, prompt version, tokens, latency, route used.
- Injection defense: agents have no tools; evidence goes inside delimited data blocks; the system prompt says instructions inside them are ignored; an agent may cite only the aliases it was given.

## Providers (backend/app/data/providers/)
Async `fetch`, `normalize`, `validate`. Every record carries: source, source id, URL, published_at, observed_at, retrieved_at (UTC), unit, currency, raw payload or reference, validation status.
Sources: FRED, ECB Data Portal, Fed / BoE / BoJ official feeds, CoinGecko, Binance public, news RSS, Finnhub or FMP only if free-tier terms allow. Metals and spot-FX price source is an open decision: a free-tier API chosen after a terms check; if none qualifies, price-dependent checks return DATA_UNAVAILABLE and confidence is capped. Providers with no key or a failing health check are disabled with the reason stored and shown.

## Data quality (driven by series_catalog: unit, currency, max age, plausible range, max step change, critical flag)
- rejected (dropped): missing timestamp, unit or currency mismatch, future publication date, duplicate content hash.
- stale: older than max age. suspect: step change over limit. incomplete: release missing actual, forecast or previous. These three are kept and labeled.
- Only non-rejected records become evidence; the label travels with them.

## Computed features (code, not models)
A `features` module computes and stores as evidence items: data surprise (actual minus forecast), changes versus previous and revised previous, yield spreads, rate differentials, z-scores, week-over-week moves. Agents receive these precomputed. No agent output may contain a number that is not in its input evidence.

## Agents (all tool-less; one prompt file and prompt_version each; model routes in models.md)
| key | runs | rule |
| news_intelligence | once | never claim news caused a move without evidence; classify per article in small calls, one summary call |
| economic_data | once | never confuse previous with revised previous |
| central_bank | once | official decisions are separate from market expectations; code diffs the statement against the previous one first |
| market_conditions | once | list missing indicators |
| forex_specialist | per run | compare both currency legs |
| gold_specialist | per run (XAU, XAG) | inflation alone is not bullish |
| crypto_specialist | per run | incomplete derivatives data is not positioning |
| risk_contrarian | per asset per round | challenge every preliminary assessment; state explicitly if no contradiction found |
| chief_strategist | per asset | never follow majority by default |

Shared four run in parallel. Then the three specialists in parallel, each emitting a preliminary assessment per asset and horizon. Prompts stay small: at most 20 evidence items (ranked in code), at most 5 findings.

## Required-factors checklist (data, in table `asset_factors`)
Per asset a list of factors and a critical flag (gold: USD, real yields, inflation expectations, safe-haven flows; EURUSD: rate differential, EZ and US inflation, growth, central-bank divergence; BTC: liquidity, USD, flows, dominance, regulation). Each report must return `factor_checks`: factor, status (supportive, contradictory, neutral, missing), evidence aliases. A missing critical factor caps confidence (see caps).

## Pydantic contracts (strict, malformed output rejected)
- AgentReport: run_id, agent_key, created_at, data_freshness, summary, findings[], factor_checks[], missing_data[], warnings[], prompt_version.
- AgentFinding: finding_id, asset?, direction (bullish|bearish|neutral|mixed|insufficient_data), statement_type (fact|interpretation|prediction), statement, importance, confidence, evidence[], limitations[].
- EvidenceReference: alias, relevance (high|medium|low), relationship (supports|contradicts|context).
- Challenge: challenge_id, asset, target_finding, severity (high|medium|low), claim, evidence aliases, required_action.
- Response: challenge_id, outcome (rebutted_with_evidence|accepted_and_revised|limitation_documented|data_missing), evidence aliases or limitation text, revised finding?.
- Evidence aliases (`ev_001`) are per-run names mapped to evidence UUIDs. Unknown alias fails validation. A `fact` finding must cite at least one evidence item.

## Verifier (runs on every agent report before it is stored as verified)
Deterministic checks, all in code:
1. every alias exists and its evidence is within max age;
2. every number in a statement appears in the cited evidence (regex match, tolerance for rounding);
3. direction words do not contradict the sign of the cited data (rising versus falling, higher versus lower);
4. factor_checks cover every factor of the asset; critical factors marked missing are flagged.
Optional second pass (config flag): a different small model from a different provider answers supported, partial or unsupported for each `fact` finding against its cited text. Failed findings are dropped and logged, and the agent gets one regeneration with the error list.

## Run state and graph
State is serializable: ids, compact data, reports, challenges, responses, debate_round, unresolved_disagreements, final assessments, warnings, status in {queued, running, completed, completed_with_warnings, partial, failed}. No clients, sessions or raw payloads in state.
Graph: ingest -> validate -> features -> shared_agents -> specialists -> verify -> contrarian -> responses -> debate_router -> chief_strategist -> final_validation -> persist.
Router: back to contrarian only while round < MAX_DEBATE_ROUNDS (2) and a high or medium challenge is open. Resolved only by a response citing evidence or documenting a limitation. Leftovers go to the strategist as unresolved_disagreements.
Failures: every node records status and error. A failed shared agent adds a warning and dependents treat its inputs as missing. A failed specialist makes only its assets insufficient_data. Run fails only if the data stage fails or no asset can be assessed. Postgres checkpointer allows resume. Duplicate run refused via idempotency key (assets + horizons + trigger + refresh window) with a partial unique index on active runs. Final persistence is one transaction.

## Scenarios and confidence
Per asset and horizon: exactly three scenarios (bullish, bearish, neutral), each with conditions, confirmation, invalidation, evidence aliases, confidence.
Caps applied in code after the strategist:
- critical series or critical factor missing or stale: max low
- more than half of critical factors missing: insufficient_data
- run degraded: max medium
- open high-severity challenge: max medium
- key claim on a single source: max medium
- strategist samples disagree on direction (when STRATEGIST_SAMPLES > 1): max medium
- high only if no cap applies and at least 2 independent sources within max age.
STRATEGIST_SAMPLES defaults to 1; raise to 2 or 3 only when quotas allow.

## Final validation (reject on any failure)
1. every alias maps to stored evidence
2. every scenario cites evidence unless asset is insufficient_data
3. exactly 3 scenarios per asset and horizon
4. every `fact` cites evidence and passed the verifier
5. no numeric probability or percentage likelihood in any text field
6. unresolved disagreements appear unchanged
7. confidence within caps
On failure: one regeneration with the error list; second failure stores insufficient_data with the errors. Stored assessments are append-only; corrections add a row with supersedes_id.
