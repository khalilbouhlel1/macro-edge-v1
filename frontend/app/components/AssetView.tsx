import Link from "next/link";

import { Notice } from "./Notice";
import { badge, muted, panel } from "../../lib/ui";
import type { Assessment } from "../../lib/types";

const HORIZONS = ["short", "medium", "long"];

export function AssetView({
  symbol,
  name,
  assessments,
  selectedHorizon,
}: {
  symbol: string;
  name: string | null;
  assessments: Assessment[];
  selectedHorizon: string | null;
}) {
  const visible = selectedHorizon
    ? assessments.filter((assessment) => assessment.horizon === selectedHorizon)
    : assessments;

  return (
    <section>
      <h1 className="text-2xl font-bold">
        {symbol} {name && <span className={`${muted} text-base font-normal`}>{name}</span>}
      </h1>

      <nav aria-label="Horizon" className="my-4 flex gap-2">
        <Link
          href={`/markets/${symbol}`}
          className={`rounded-full border px-3 ${
            selectedHorizon === null ? "border-slate-300 font-bold" : "border-slate-800"
          }`}
        >
          all
        </Link>
        {HORIZONS.map((horizon) => (
          <Link
            key={horizon}
            href={`/markets/${symbol}?horizon=${horizon}`}
            className={`rounded-full border px-3 ${
              selectedHorizon === horizon ? "border-slate-300 font-bold" : "border-slate-800"
            }`}
          >
            {horizon}
          </Link>
        ))}
      </nav>

      {visible.length === 0 && (
        <p className={muted}>No assessments for this horizon yet.</p>
      )}

      {visible.map((assessment) => (
        <article key={assessment.id} className={panel}>
          <h2 className="text-lg font-semibold">
            {assessment.horizon} · <span className={badge}>{assessment.direction}</span>{" "}
            <span className={badge}>confidence: {assessment.confidence}</span>
          </h2>
          <p>{assessment.summary}</p>
          {assessment.unresolved_disagreements.length > 0 && (
            <p className="text-amber-400">
              unresolved: {assessment.unresolved_disagreements.join(", ")}
            </p>
          )}
          {assessment.validation_errors.length > 0 && (
            <p className="text-amber-400">
              {assessment.validation_errors.length} validation error(s); stored as insufficient_data
            </p>
          )}
          <h3 className="mt-3 font-semibold">Scenarios</h3>
          <ul className="grid list-none gap-4 p-0 sm:grid-cols-3">
            {assessment.scenarios.map((scenario) => (
              <li key={scenario.scenario_type} className="rounded-lg border border-slate-800 p-3">
                <strong>{scenario.scenario_type}</strong>{" "}
                <span className={badge}>{scenario.confidence}</span>
                <p className="mt-1">{scenario.conditions}</p>
                <p className={`${muted} text-sm`}>Confirmation: {scenario.confirmation}</p>
                <p className={`${muted} text-sm`}>Invalidation: {scenario.invalidation}</p>
                <p className={`${muted} text-sm`}>
                  Evidence: {scenario.evidence.join(", ") || "none"}
                </p>
              </li>
            ))}
          </ul>
          <p className={`${muted} text-sm`}>
            Supporting: {assessment.supporting_evidence.join(", ") || "none"} · Contradictory:{" "}
            {assessment.contradictory_evidence.join(", ") || "none"}
          </p>
        </article>
      ))}

      <Notice />
    </section>
  );
}
