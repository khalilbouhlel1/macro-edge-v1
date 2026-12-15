import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DashboardView } from "./DashboardView";
import type { Dashboard } from "../../lib/types";

const dashboard: Dashboard = {
  latest_run: {
    id: "run-1",
    status: "completed",
    degraded: true,
    debate_round: 2,
    created_at: "2026-12-14T12:00:00Z",
  },
  assessments: [
    {
      asset: "EURUSD",
      horizon: "short",
      direction: "bullish",
      confidence: "medium",
      summary: "Rate differential supports the euro.",
      created_at: "2026-12-14T12:00:00Z",
    },
  ],
  events: [
    {
      event_name: "CPI",
      currency: "USD",
      scheduled_at: "2026-12-18T13:30:00Z",
      importance: "high",
    },
  ],
  news: [
    {
      title: "Fed holds rates",
      url: "https://example.test/story",
      published_at: "2026-12-14T10:00:00Z",
    },
  ],
  provider_warnings: [{ source: "fred", status: "disabled", reason: "FRED_API_KEY is not configured" }],
  stale_evidence: 4,
};

describe("DashboardView", () => {
  it("shows the run, degraded and stale warnings, assessments, events and news", () => {
    render(<DashboardView dashboard={dashboard} />);

    expect(screen.getByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "completed" })).toHaveAttribute(
      "href",
      "/analysis/run-1"
    );
    expect(screen.getByText("degraded")).toBeInTheDocument();
    expect(screen.getByText("4 stale or suspect evidence items")).toBeInTheDocument();
    expect(screen.getByText(/FRED_API_KEY is not configured/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "EURUSD" })).toHaveAttribute("href", "/markets/EURUSD");
    expect(screen.getByText("Rate differential supports the euro.")).toBeInTheDocument();
    expect(screen.getByText(/CPI/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Fed holds rates" })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("Research aid, not financial advice.");
  });

  it("explains when the API is unreachable", () => {
    render(<DashboardView dashboard={null} />);
    expect(screen.getByText(/API is not reachable/)).toBeInTheDocument();
    expect(screen.getByRole("note")).toBeInTheDocument();
  });
});
