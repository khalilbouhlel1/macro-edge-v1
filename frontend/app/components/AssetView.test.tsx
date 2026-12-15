import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AssetView } from "./AssetView";
import type { Assessment } from "../../lib/types";

function assessment(overrides: Partial<Assessment> = {}): Assessment {
  return {
    id: "assessment-1",
    run_id: "run-1",
    asset: "EURUSD",
    horizon: "short",
    direction: "bullish",
    confidence: "medium",
    summary: "short summary",
    supporting_evidence: ["ev_001"],
    contradictory_evidence: [],
    unresolved_disagreements: ["r2_ch_EURUSD"],
    validation_errors: [],
    supersedes_id: null,
    created_at: "2026-12-14T12:00:00Z",
    scenarios: [
      {
        scenario_type: "bullish",
        confidence: "medium",
        conditions: "conditions",
        confirmation: "confirms",
        invalidation: "invalidates",
        evidence: ["ev_001"],
      },
    ],
    ...overrides,
  };
}

describe("AssetView", () => {
  it("shows scenarios, evidence and unresolved disagreements", () => {
    render(
      <AssetView
        symbol="EURUSD"
        name="Euro / US Dollar"
        assessments={[assessment()]}
        selectedHorizon={null}
      />
    );

    expect(screen.getByRole("heading", { name: /EURUSD/ })).toBeInTheDocument();
    expect(screen.getByText(/unresolved: r2_ch_EURUSD/)).toBeInTheDocument();
    expect(screen.getByText("Confirmation: confirms")).toBeInTheDocument();
    expect(screen.getByText("Invalidation: invalidates")).toBeInTheDocument();
    expect(screen.getByText(/Supporting: ev_001/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "short" })).toHaveAttribute(
      "href",
      "/markets/EURUSD?horizon=short"
    );
    expect(screen.getByRole("note")).toHaveTextContent("Research aid, not financial advice.");
  });

  it("filters assessments by horizon", () => {
    render(
      <AssetView
        symbol="EURUSD"
        name={null}
        assessments={[
          assessment({ id: "a", horizon: "short", summary: "short view" }),
          assessment({ id: "b", horizon: "long", summary: "long view" }),
        ]}
        selectedHorizon="long"
      />
    );

    expect(screen.queryByText("short view")).not.toBeInTheDocument();
    expect(screen.getByText("long view")).toBeInTheDocument();
  });
});
