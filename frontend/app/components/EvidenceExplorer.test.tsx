import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { EvidenceExplorer } from "./EvidenceExplorer";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("EvidenceExplorer", () => {
  it("looks up an evidence id and shows its provenance", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          id: "e1",
          evidence_type: "news",
          feature_key: null,
          statement: "Fed holds rates",
          source: "fed_press",
          source_url: "https://example.test/story",
          published_at: null,
          observed_at: "2026-12-14T12:00:00Z",
          retrieved_at: "2026-12-14T12:00:00Z",
          quality: "valid",
          verification_status: "unverified",
        }),
      })
    );

    render(<EvidenceExplorer />);
    fireEvent.change(screen.getByLabelText("Evidence id"), { target: { value: "e1" } });
    fireEvent.click(screen.getByRole("button", { name: "Look up" }));

    await waitFor(() => expect(screen.getByText("Fed holds rates")).toBeInTheDocument());
    expect(screen.getByText(/fed_press/)).toBeInTheDocument();
    expect(screen.getByText(/observed/)).toBeInTheDocument();
    expect(screen.getByText("unverified")).toBeInTheDocument();
  });

  it("reports an unknown id", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 404 }));

    render(<EvidenceExplorer />);
    fireEvent.change(screen.getByLabelText("Evidence id"), { target: { value: "nope" } });
    fireEvent.click(screen.getByRole("button", { name: "Look up" }));

    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("No evidence with this id.")
    );
  });
});
