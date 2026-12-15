import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CalendarView } from "./CalendarView";
import { NewsView } from "./NewsView";
import { ProvidersView } from "./ProvidersView";

describe("NewsView", () => {
  it("lists news with its quality label", () => {
    render(
      <NewsView
        items={[
          {
            id: "n1",
            title: "Fed holds rates",
            url: "https://example.test/story",
            summary: null,
            published_at: "2026-12-14T10:00:00Z",
            observed_at: "2026-12-14T10:00:00Z",
            validation_status: "stale",
          },
        ]}
      />
    );
    expect(screen.getByRole("link", { name: "Fed holds rates" })).toHaveAttribute(
      "href",
      "https://example.test/story"
    );
    expect(screen.getByText("stale")).toBeInTheDocument();
    expect(screen.getByRole("note")).toBeInTheDocument();
  });

  it("handles an unreachable API", () => {
    render(<NewsView items={null} />);
    expect(screen.getByText(/API is not reachable/)).toBeInTheDocument();
  });
});

describe("CalendarView", () => {
  it("renders events with actual, forecast and previous", () => {
    render(
      <CalendarView
        items={[
          {
            id: "e1",
            event_name: "CPI",
            currency: "USD",
            scheduled_at: "2026-12-18T13:30:00Z",
            importance: "high",
            actual: 3.2,
            forecast: 3.0,
            previous: 2.9,
            unit: "percent",
          },
        ]}
      />
    );
    expect(screen.getByText("CPI")).toBeInTheDocument();
    expect(screen.getByText("3.2")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByRole("note")).toBeInTheDocument();
  });
});

describe("ProvidersView", () => {
  it("shows provider health and agent routes with probe results", () => {
    render(
      <ProvidersView
        data={{
          providers: [
            {
              name: "google",
              base_url: "https://generativelanguage.googleapis.com/v1beta/openai",
              key_configured: true,
              limits: {},
            },
          ],
          agents: [
            {
              agent: "news_intelligence",
              routes: [
                {
                  provider: "google",
                  model: "gemini-flash-lite-latest",
                  probe_mode: "schema",
                  latency_ms: 120,
                  checked_at: "2026-12-14T12:00:00Z",
                },
              ],
            },
          ],
        }}
      />
    );
    expect(screen.getByText("google", { selector: "strong" })).toBeInTheDocument();
    expect(screen.getByText("key configured")).toBeInTheDocument();
    expect(screen.getByText(/gemini-flash-lite-latest/)).toBeInTheDocument();
    expect(screen.getByText("schema")).toBeInTheDocument();
    expect(screen.getByText("120 ms")).toBeInTheDocument();
    expect(screen.getByRole("note")).toBeInTheDocument();
  });
});
