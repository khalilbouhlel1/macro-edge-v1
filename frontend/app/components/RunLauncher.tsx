"use client";

import { useState } from "react";

import { browserApiBase } from "../../lib/api";
import { button, panel } from "../../lib/ui";

const MVP_ASSETS = ["XAUUSD", "EURUSD", "BTCUSD"];
const HORIZONS = ["short", "medium", "long"];

export function RunLauncher() {
  const [message, setMessage] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function requestAnalysis() {
    setPending(true);
    setMessage(null);
    try {
      const response = await fetch(`${browserApiBase}/api/v1/analysis/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          assets: MVP_ASSETS,
          horizons: HORIZONS,
          trigger_type: "manual",
        }),
      });
      const body = await response.json();
      if (response.status === 202) {
        setMessage(`Run ${body.analysis_id} queued.`);
      } else if (response.status === 409) {
        setMessage("An identical run is already active.");
      } else {
        setMessage(body.message ?? `Request failed (${response.status}).`);
      }
    } catch {
      setMessage("The API is not reachable.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className={panel}>
      <h2 className="text-lg font-semibold">Request analysis</h2>
      <button onClick={requestAnalysis} disabled={pending} className={button}>
        {pending ? "Requesting..." : "Run analysis on XAUUSD, EURUSD, BTCUSD"}
      </button>
      {message !== null && <p role="status" className="text-sm text-slate-300">{message}</p>}
    </div>
  );
}
