# Data model

SQLAlchemy models are the source of truth. Alembic migrations are generated from them, reviewed by hand, one per milestone. Rules: UUID primary keys, timestamptz in UTC, foreign keys everywhere, no raw SQL outside repositories.

| Group | Tables | Notes |
| Reference | assets, data_sources (incl. terms_url), series_catalog, asset_factors, agent_definitions | idempotent seed command; asset_factors holds the required-factors checklist with a critical flag |
| Ingestion | raw_data_events, news_articles, economic_events, economic_observations, market_observations | dedupe on (source_id, content_hash), never on a nullable external id; store a vintage so revisions are kept, not overwritten |
| Evidence | evidence_items, finding_evidence | evidence_items also holds computed features (type `feature`); finding_evidence links findings to evidence by FK |
| Runs | analysis_runs, agent_runs, agent_findings, agent_messages | analysis_runs: idempotency_key, degraded flag, partial unique index on active runs; agent_runs: provider, model, route index, fallback reason, prompt version, tokens, latency, probe mode used; agent_findings: verification_status and verifier notes |
| Debate | debate_rounds, debate_messages | messages reference findings by FK, carry resolution state |
| Output | macro_assessments, market_scenarios, assessment_outcomes | one assessment per (run, asset, horizon); scenarios unique per (assessment, type); supersedes_id for corrections; outcomes store realized move at horizon end |
| Ops | provider_probes | last capability probe result per route: models seen, schema mode, latency, checked_at |

Field essentials:
- raw_data_events / news / economic tables: source_id, published_at, observed_at, retrieved_at, source_url, payload JSONB, validation_status, content_hash.
- economic_events: event_name, currency, scheduled_at, importance, actual, forecast, previous, revised_previous, unit.
- evidence_items: evidence_type, statement, source_url, timestamps, quality, verification_status.
- macro_assessments: direction, confidence, horizon, summary, supporting and contradictory evidence ids, unresolved_disagreements, factor_checks, strategist_output.
- market_scenarios: scenario_type, confidence, conditions, confirmation, invalidation, evidence ids.

Rules:
- Output tables are append-only: application role has INSERT and SELECT only.
- Raw payloads pruned after a configurable retention (default 90 days); hashes and normalized rows kept.
- Provider, model and prompt version stored on every agent run (no provider keys, ever).
- Documented pg_dump backup and restore, tested in M8.
