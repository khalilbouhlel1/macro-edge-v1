import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RunProgress } from "./RunProgress";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("RunProgress", () => {
  it("polls while active and stops when the run completes", async () => {
    vi.useFakeTimers();
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: "running" }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ status: "completed" }) });
    vi.stubGlobal("fetch", fetchMock);

    render(<RunProgress runId="run-1" initialStatus="queued" />);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("running");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("status")).toHaveTextContent("completed");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("does not poll a finished run", () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<RunProgress runId="run-1" initialStatus="completed" />);
    vi.advanceTimersByTime(9000);

    expect(fetchMock).not.toHaveBeenCalled();
  });
});
