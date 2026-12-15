import Link from "next/link";

import { Notice } from "./Notice";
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
      <h1>
        {symbol} {name && <span className="muted">{name}</span>}
      </h1>

      <nav className="tabs" aria-label="Horizon">
        <Link href={`/markets/${symbol}`} className={selectedHorizon === null ? "active" : ""}>
          all
        </Link>
        {HORIZONS.map((horizon) => (
          <Link
            key={horizon}
            href={`/markets/${symbol}?horizon=${horizon}`}
            className={selectedHorizon === horizon ? "active" : ""}
          >
            {horizon}
          </Link>
        ))}
      </nav>

      {visible.length === 0 && <p className="muted">No assessments for this horizon yet.</p>}

      {visible.map((assessment) => (
        <article key={assessment.id} className="panel">
          <h2>
            {assessment.horizon} ·{" "}
            <span className={`badge ${assessment.direction}`}>{assessment.direction}</span>{" "}
            <span className="badge">confidence: {assessment.confidence}</span>
          </h2>
          <p>{assessment.summary}</p>
          {assessment.unresolved_disagreements.length > 0 && (
            <p className="badge warn">
              unresolved: {assessment.unresolved_disagreements.join(", ")}
            </p>
          )}
          {assessment.validation_errors.length > 0 && (
            <p className="badge warn">
              {assessment.validation_errors.length} validation error(s); stored as insufficient_data
            </p>
          )}
          <h3>Scenarios</h3>
          <ul className="cards">
            {assessment.scenarios.map((scenario) => (
              <li key={scenario.scenario_type} className="card">
                <strong>{scenario.scenario_type}</strong>{" "}
                <span className="badge">{scenario.confidence}</span>
                <p>{scenario.conditions}</p>
                <p className="muted">Confirmation: {scenario.confirmation}</p>
                <p className="muted">Invalidation: {scenario.invalidation}</p>
                <p className="muted">Evidence: {scenario.evidence.join(", ") || "none"}</p>
              </li>
            ))}
          </ul>
          <p className="muted">
            Supporting: {assessment.supporting_evidence.join(", ") || "none"} · Contradictory:{" "}
            {assessment.contradictory_evidence.join(", ") || "none"}
          </p>
        </article>
      ))}

      <Notice />
    </section>
  );
}
