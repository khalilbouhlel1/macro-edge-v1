"use client";

import { useState } from "react";

import { browserApiBase } from "../../lib/api";
import type { EvidenceDetail } from "../../lib/types";

export function EvidenceExplorer() {
  const [evidenceId, setEvidenceId] = useState("");
  const [evidence, setEvidence] = useState<EvidenceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function lookup(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setEvidence(null);
    const response = await fetch(`${browserApiBase}/api/v1/evidence/${evidenceId.trim()}`);
    if (response.status === 404) {
      setError("No evidence with this id.");
      return;
    }
    if (!response.ok) {
      setError(`Lookup failed (${response.status}).`);
      return;
    }
    setEvidence(await response.json());
  }

  return (
    <div className="panel">
      <h2>Evidence explorer</h2>
      <form onSubmit={lookup}>
        <label htmlFor="evidence-id">Evidence id</label>{" "}
        <input
          id="evidence-id"
          value={evidenceId}
          onChange={(event) => setEvidenceId(event.target.value)}
          placeholder="UUID"
        />{" "}
        <button type="submit">Look up</button>
      </form>
      {error !== null && <p role="alert">{error}</p>}
      {evidence !== null && (
        <article className="card">
          <p>{evidence.statement}</p>
          <p className="muted">
            {evidence.source} · {evidence.source_url}
          </p>
          <p className="muted">
            observed {evidence.observed_at} · retrieved {evidence.retrieved_at}
          </p>
          <p>
            <span className="badge">{evidence.evidence_type}</span>{" "}
            <span className="badge">{evidence.quality}</span>{" "}
            <span className="badge">{evidence.verification_status}</span>
          </p>
        </article>
      )}
    </div>
  );
}
