import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AnalysisView } from "./AnalysisView";
import type { AgentRunItem, DebateRoundItem, RunDetail } from "../../lib/types";

const run: RunDetail = {
  id: "12345678-abcd",
  status: "completed",
  trigger_type: "manual",
  assets: ["EURUSD"],
  horizons: ["short"],
  degraded: true,
  degraded_reasons: ["forex_specialist: rate limited"],
  warnings: ["No contradiction found for EURUSD"],
  debate_round: 2,
  error: null,
  created_at: "2026-12-14T12:00:00Z",
  started_at: "2026-12-14T12:00:01Z",
  completed_at: "2026-12-14T12:05:00Z",
  completed_agents: ["forex_specialist"],
  failed_agents: [],
  findings_count: 1,
};

const agents: AgentRunItem[] = [
  {
    id: "ar1",
    agent_key: "forex_specialist",
    provider: "mistral",
    model: "mistral-medium-latest",
    route_index: 1,
    fallback_reason: "mistral/mistral-medium-latest: rate limited",
    prompt_version: "v1",
    probe_mode: "json",
    prompt_tokens: 100,
    completion_tokens: 50,
    latency_ms: 900,
    status: "ok",
    error: null,
    created_at: "2026-12-14T12:01:00Z",
  },
];

const debate: DebateRoundItem[] = [
  {
    round_number: 1,
    created_at: "2026-12-14T12:02:00Z",
    messages: [
      {
        id: "m1",
        role: "challenge",
        challenge_id: "r1_ch_EURUSD",
        asset: "EURUSD",
        severity: "high",
        claim: "The assessment is weak.",
        evidence: ["ev_001"],
        required_action: "Cite stronger evidence.",
        outcome: null,
        resolution_state: "open",
        limitation: null,
        created_at: "2026-12-14T12:02:00Z",
      },
      {
        id: "m2",
        role: "response",
        challenge_id: "r1_ch_EURUSD",
        asset: "EURUSD",
        severity: null,
        claim: null,
        evidence: [],
        required_action: null,
        outcome: "data_missing",
        resolution_state: "unresolved",
        limitation: null,
        created_at: "2026-12-14T12:03:00Z",
      },
    ],
  },
];

describe("AnalysisView", () => {
  it("shows progress, degraded warnings, agent activity and the debate", () => {
    render(<AnalysisView run={run} agents={agents} debate={debate} />);

    expect(screen.getByRole("status")).toHaveTextContent("completed");
    expect(screen.getByText(/degraded: forex_specialist: rate limited/)).toBeInTheDocument();
    expect(screen.getByText("No contradiction found for EURUSD")).toBeInTheDocument();
    expect(screen.getByText("mistral/mistral-medium-latest")).toBeInTheDocument();
    expect(screen.getByText("Round 1")).toBeInTheDocument();
    expect(screen.getByText("The assessment is weak.")).toBeInTheDocument();
    expect(screen.getAllByText("unresolved").length).toBeGreaterThan(0);
    expect(screen.getByRole("note")).toBeInTheDocument();
  });

  it("handles a missing run", () => {
    render(<AnalysisView run={null} agents={null} debate={null} />);
    expect(screen.getByText(/Run not found/)).toBeInTheDocument();
  });
});
