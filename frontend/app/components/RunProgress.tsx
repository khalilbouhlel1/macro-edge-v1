"use client";

import { useEffect, useState } from "react";

import { browserApiBase } from "../../lib/api";

const ACTIVE_STATUSES = new Set(["queued", "running"]);

export function RunProgress({
  runId,
  initialStatus,
}: {
  runId: string;
  initialStatus: string;
}) {
  const [status, setStatus] = useState(initialStatus);
  const [pollError, setPollError] = useState<string | null>(null);

  useEffect(() => {
    if (!ACTIVE_STATUSES.has(status)) return;
    const timer = setInterval(async () => {
      try {
        const response = await fetch(`${browserApiBase}/api/v1/analysis/${runId}`);
        if (!response.ok) return;
        const body = await response.json();
        setStatus(body.status);
      } catch {
        setPollError("polling failed");
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [runId, status]);

  return (
    <p role="status" className="panel">
      Run status: <strong>{status}</strong>
      {pollError !== null && <span className="badge warn"> {pollError}</span>}
    </p>
  );
}
