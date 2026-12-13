# Models: free hosted APIs, routes, limits

Free tiers rotate and sources disagree. Nothing here is hardcoded: routes, limits and model names live in `config/model_routes.yaml`, and the owner checks each provider dashboard at signup and records the real limits there.

## Route config (example shape)
```yaml
providers:
  groq:       {base_url: "...", key_env: GROQ_API_KEY,       limits: {rpm: 30, rpd: 1000, tpm: 8000, tpd: 200000}}
  cerebras:   {base_url: "...", key_env: CEREBRAS_API_KEY,   limits: {rpm: 30, tpm: 60000}}
  google:     {base_url: "...", key_env: GOOGLE_API_KEY,     limits: {}}      # per project and model
  mistral:    {base_url: "...", key_env: MISTRAL_API_KEY,    limits: {}}
  cloudflare: {base_url: "...", key_env: CLOUDFLARE_API_KEY, limits: {rpm: 300}}
  nvidia:     {base_url: "...", key_env: NVIDIA_API_KEY,     limits: {rpm: 40, rpd: 10000}}
agents:
  news_intelligence: [{provider: cloudflare, model: SMALL}, {provider: groq, model: SMALL}]
  chief_strategist:  [{provider: google, model: LARGEST}, {provider: nvidia, model: LARGE}]
```
Each agent has an ordered route list: primary first, fallbacks after. Values above are placeholders; fill real names from each provider's `/models` endpoint.

## Suggested defaults (verify first)
| Agent | Primary | Fallback |
| news_intelligence | Cloudflare Workers AI small model or Groq gpt-oss-20b (high call volume) | the other |
| economic_data, market_conditions | Google AI Studio flash or flash-lite | Mistral Small |
| central_bank | Google AI Studio flash (long context) | Mistral Large |
| forex, gold, crypto specialists | Cerebras gpt-oss-120b if still free, else Groq gpt-oss-120b | NVIDIA NIM |
| risk_contrarian | Mistral Small or Large (different family from the specialists) | a Gemini model |
| chief_strategist | largest free Gemini model | NVIDIA NIM or OpenRouter :free |
| verifier (optional) | small model from a provider the author agent did not use | none |

Rules: the contrarian is never weaker than the specialists and never the same model family. Spread agents over providers so quotas do not stack on one key. Different models of one provider have separate quotas on some providers; the limiter tracks per (provider, model).

## One client
A single OpenAI-compatible client (base_url + key) serves all providers. Add a provider by adding config, not code. Providers that are not OpenAI-compatible are out of scope.

## Rate limiter (Redis, per provider and model)
Token bucket for requests per minute and tokens per minute; counters for per-day limits. Estimate prompt tokens before the call. When a bucket is empty, wait if the wait is under the agent timeout, otherwise move to the next route. Honor 429 and Retry-After. Circuit-breaker a route after repeated failures and record the pause. Tokens per minute usually bind before requests do, so keep prompts small.

## Capability probe (runs at startup and on demand, results cached and stored)
For every configured route: list models and drop routes whose model no longer exists; send one small schema request and record whether JSON-schema output, JSON mode only, or neither works; record latency. The router picks the strongest supported mode per route (schema, else JSON mode plus repair, else route disabled for structured agents). `/ready` reports routes per agent.

## Run budget and cadence
Per run: max calls (default 60) and max tokens (configurable; tune after M3 measurements). Exceeded means the run ends `partial` with completed reports kept. Default full-analysis interval is 12 hours, not 4: macro data moves slowly and free token quotas are small. A run is `degraded` when any agent used a fallback provider or a smaller model than its primary; the reason is stored per agent run and shown in the UI. Degraded caps confidence at medium.

## Terms and data
Some free tiers may train on prompts (check each provider; Google outside the EU, UK and EEA, Mistral's free tier on opt-in) or are trial or non-commercial only. Prompts contain public data only. Never send keys or personal data. Record each provider's terms URL in `data_sources`-style config and note restrictions in PROJECT_MAP.md.

## Output mode
Prefer provider JSON-schema output when the probe says it works. Always validate with Pydantic and run the repair loop (max 2 attempts) regardless. Temperature 0 for classification and extraction, 0.1 to 0.2 elsewhere. Disable thinking or reasoning output on extraction tasks if the provider allows it, and strip reasoning text before parsing.
