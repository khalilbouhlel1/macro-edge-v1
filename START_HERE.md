# START_HERE

This pack is sized for free models: one small always-loaded file (AGENTS.md, also copied as CLAUDE.md), three spec files, one model-routes file, one short file per milestone.

## Setup
1. Unzip into an empty project folder and `git init`.
2. Create free API keys for the providers you want (see docs/spec/models.md). Put keys only in `.env`, never in prompts or chat.
3. At signup, copy each provider's real limits and terms into config/model_routes.yaml and docs/PROJECT_MAP.md. The numbers in models.md are placeholders from third-party pages.

## One session per milestone
Paste this, changing the milestone number:

> Do milestone M0. Read only AGENTS.md and docs/milestones/M0.md, plus the spec files that milestone names. State 3 to 5 assumptions, then write the failing test for each goal, implement the minimum, run all tests, and update docs/PROJECT_MAP.md. Stop when the goal passes.

Start every later session with: "Read docs/PROJECT_MAP.md and continue with M<n>."

## If a free model struggles
- Split the milestone's Build list into two sessions.
- Give it only the one spec file it needs.
- Try a different free model on the same milestone and keep the one whose tests pass with fewer fixes. Never paste `.env` into a free coding model, some free offers may train on prompts.
- Free coding models and free app models are separate choices; app routes live in config/model_routes.yaml.

## Order
M0 foundation, M1 data, M2 evidence and features, M3 LLM client and shared agents, M4 specialists and verifier, M5 orchestration and debate, M6 strategist, validation and evaluation, M7 dashboard, M8 hardening.
