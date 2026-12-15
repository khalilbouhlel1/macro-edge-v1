export interface DashboardRun {
  id: string;
  status: string;
  degraded: boolean;
  debate_round: number;
  created_at: string;
}

export interface DashboardAssessment {
  asset: string;
  horizon: string;
  direction: string;
  confidence: string;
  summary: string;
  created_at: string;
}

export interface DashboardEvent {
  event_name: string;
  currency: string;
  scheduled_at: string;
  importance: string;
}

export interface DashboardNews {
  title: string;
  url: string;
  published_at: string | null;
}

export interface DashboardWarning {
  source: string;
  status: string;
  reason: string | null;
}

export interface Dashboard {
  latest_run: DashboardRun | null;
  assessments: DashboardAssessment[];
  events: DashboardEvent[];
  news: DashboardNews[];
  provider_warnings: DashboardWarning[];
  stale_evidence: number;
}

export interface Scenario {
  scenario_type: string;
  confidence: string;
  conditions: string;
  confirmation: string;
  invalidation: string;
  evidence: string[];
}

export interface Assessment {
  id: string;
  run_id: string;
  asset: string;
  horizon: string;
  direction: string;
  confidence: string;
  summary: string;
  supporting_evidence: string[];
  contradictory_evidence: string[];
  unresolved_disagreements: string[];
  validation_errors: unknown[];
  supersedes_id: string | null;
  created_at: string;
  scenarios: Scenario[];
}

export interface NewsItem {
  id: string;
  title: string;
  url: string;
  summary: string | null;
  published_at: string | null;
  observed_at: string | null;
  validation_status: string;
}

export interface CalendarItem {
  id: string;
  event_name: string;
  currency: string;
  scheduled_at: string;
  importance: string;
  actual: number | null;
  forecast: number | null;
  previous: number | null;
  unit: string | null;
}

export interface AgentRunItem {
  id: string;
  agent_key: string;
  provider: string | null;
  model: string | null;
  route_index: number | null;
  fallback_reason: string | null;
  prompt_version: string;
  probe_mode: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  latency_ms: number | null;
  status: string;
  error: string | null;
  created_at: string;
}

export interface DebateMessageItem {
  id: string;
  role: string;
  challenge_id: string;
  asset: string;
  severity: string | null;
  claim: string | null;
  evidence: string[];
  required_action: string | null;
  outcome: string | null;
  resolution_state: string;
  limitation: string | null;
  created_at: string;
}

export interface DebateRoundItem {
  round_number: number;
  created_at: string;
  messages: DebateMessageItem[];
}

export interface RunDetail {
  id: string;
  status: string;
  trigger_type: string;
  assets: string[];
  horizons: string[];
  degraded: boolean;
  degraded_reasons: string[];
  warnings: string[];
  debate_round: number;
  error: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  completed_agents: string[];
  failed_agents: { agent_key: string; error: string | null }[];
  findings_count: number;
}

export interface ProviderInfo {
  name: string;
  base_url: string;
  key_configured: boolean;
  limits: Record<string, unknown>;
}

export interface RouteInfo {
  provider: string;
  model: string;
  probe_mode: string | null;
  latency_ms: number | null;
  checked_at: string | null;
}

export interface AgentRoutes {
  agent: string;
  routes: RouteInfo[];
}

export interface Providers {
  providers: ProviderInfo[];
  agents: AgentRoutes[];
}

export interface EvidenceDetail {
  id: string;
  evidence_type: string;
  feature_key: string | null;
  statement: string;
  source: string;
  source_url: string;
  published_at: string | null;
  observed_at: string;
  retrieved_at: string;
  quality: string;
  verification_status: string;
}

export interface AssetInfo {
  symbol: string;
  name: string;
  asset_class: string;
  enabled: boolean;
}
