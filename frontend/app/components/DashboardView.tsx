import Link from "next/link";

import { Notice } from "./Notice";
import type { Dashboard } from "../../lib/types";

function formatDate(value: string | null): string {
  return value ? new Date(value).toISOString().slice(0, 16).replace("T", " ") : "unknown";
}

export function DashboardView({ dashboard }: { dashboard: Dashboard | null }) {
  if (dashboard === null) {
    return (
      <section>
        <h1>Dashboard</h1>
        <p className="muted">The API is not reachable. Start the backend and reload.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1>Dashboard</h1>

      <div className="panel">
        <h2>Latest run</h2>
        {dashboard.latest_run ? (
          <p>
            <Link href={`/analysis/${dashboard.latest_run.id}`}>
              {dashboard.latest_run.status}
            </Link>{" "}
            <span className="muted">round {dashboard.latest_run.debate_round}</span>{" "}
            {dashboard.latest_run.degraded && <span className="badge warn">degraded</span>}
          </p>
        ) : (
          <p className="muted">No analysis run yet.</p>
        )}
        {dashboard.stale_evidence > 0 && (
          <p className="badge warn">{dashboard.stale_evidence} stale or suspect evidence items</p>
        )}
        {dashboard.provider_warnings.length > 0 && (
          <ul>
            {dashboard.provider_warnings.map((warning) => (
              <li key={warning.source}>
                <span className="badge warn">{warning.status}</span> {warning.source}:{" "}
                {warning.reason ?? "no reason recorded"}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="panel">
        <h2>Latest assessments</h2>
        {dashboard.assessments.length === 0 && <p className="muted">No assessments stored.</p>}
        <ul className="cards">
          {dashboard.assessments.map((assessment) => (
            <li key={`${assessment.asset}-${assessment.horizon}`} className="card">
              <Link href={`/markets/${assessment.asset}`}>
                <strong>{assessment.asset}</strong>
              </Link>{" "}
              <span className="muted">{assessment.horizon}</span>{" "}
              <span className={`badge ${assessment.direction}`}>{assessment.direction}</span>{" "}
              <span className="badge">confidence: {assessment.confidence}</span>
              <p>{assessment.summary}</p>
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h2>Key events</h2>
        {dashboard.events.length === 0 && <p className="muted">No events yet.</p>}
        <ul>
          {dashboard.events.map((event, index) => (
            <li key={`${event.event_name}-${index}`}>
              {formatDate(event.scheduled_at)} · {event.currency} · {event.event_name} (
              {event.importance})
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h2>News</h2>
        {dashboard.news.length === 0 && <p className="muted">No news yet.</p>}
        <ul>
          {dashboard.news.map((item) => (
            <li key={item.url}>
              <a href={item.url} target="_blank" rel="noreferrer">
                {item.title}
              </a>{" "}
              <span className="muted">{formatDate(item.published_at)}</span>
            </li>
          ))}
        </ul>
      </div>

      <Notice />
    </section>
  );
}
