import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RunLauncher } from "./RunLauncher";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("RunLauncher", () => {
  it("requests an analysis and reports the queued run", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      status: 202,
      json: async () => ({ analysis_id: "run-42", status: "queued" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<RunLauncher />);
    fireEvent.click(screen.getByRole("button", { name: /Run analysis/ }));

    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("run-42"));
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/analysis/run"),
      expect.objectContaining({ method: "POST" })
    );
  });

  it("shows a duplicate refusal", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        status: 409,
        json: async () => ({ code: "RUN_ALREADY_ACTIVE", message: "duplicate" }),
      })
    );

    render(<RunLauncher />);
    fireEvent.click(screen.getByRole("button", { name: /Run analysis/ }));

    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("already active")
    );
  });
});
