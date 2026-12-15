"use client";

import { useState } from "react";

import { browserApiBase } from "../../lib/api";
import { badge, button, input, muted, panel } from "../../lib/ui";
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
    <div className={panel}>
      <h2 className="text-lg font-semibold">Evidence explorer</h2>
      <form onSubmit={lookup} className="my-2 flex flex-wrap items-center gap-2">
        <label htmlFor="evidence-id" className="text-sm">
          Evidence id
        </label>
        <input
          id="evidence-id"
          value={evidenceId}
          onChange={(event) => setEvidenceId(event.target.value)}
          placeholder="UUID"
          className={`${input} min-w-80`}
        />{" "}
        <button type="submit" className={button}>
          Look up
        </button>
      </form>
      {error !== null && (
        <p role="alert" className="text-amber-400">
          {error}
        </p>
      )}
      {evidence !== null && (
        <article className="rounded-lg border border-slate-800 p-3">
          <p>{evidence.statement}</p>
          <p className={`${muted} text-sm`}>
            {evidence.source} · {evidence.source_url}
          </p>
          <p className={`${muted} text-sm`}>
            observed {evidence.observed_at} · retrieved {evidence.retrieved_at}
          </p>
          <p className="mt-1 flex gap-1">
            <span className={badge}>{evidence.evidence_type}</span>{" "}
            <span className={badge}>{evidence.quality}</span>{" "}
            <span className={badge}>{evidence.verification_status}</span>
          </p>
        </article>
      )}
    </div>
  );
}
