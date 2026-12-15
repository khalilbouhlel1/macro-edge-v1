import Link from "next/link";

import { Notice } from "./Notice";
import { badge, badgeWarn, link, muted, panel } from "../../lib/ui";
import type { Dashboard } from "../../lib/types";

function formatDate(value: string | null): string {
  return value ? new Date(value).toISOString().slice(0, 16).replace("T", " ") : "unknown";
}

export function DashboardView({ dashboard }: { dashboard: Dashboard | null }) {
  if (dashboard === null) {
    return (
      <section>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className={muted}>The API is not reachable. Start the backend and reload.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">Dashboard</h1>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Latest run</h2>
        {dashboard.latest_run ? (
          <p>
            <Link href={`/analysis/${dashboard.latest_run.id}`} className={link}>
              {dashboard.latest_run.status}
            </Link>{" "}
            <span className={muted}>round {dashboard.latest_run.debate_round}</span>{" "}
            {dashboard.latest_run.degraded && <span className={badgeWarn}>degraded</span>}
          </p>
        ) : (
          <p className={muted}>No analysis run yet.</p>
        )}
        {dashboard.stale_evidence > 0 && (
          <p className={badgeWarn}>{dashboard.stale_evidence} stale or suspect evidence items</p>
        )}
        {dashboard.provider_warnings.length > 0 && (
          <ul className="list-disc pl-5">
            {dashboard.provider_warnings.map((warning) => (
              <li key={warning.source}>
                <span className={badgeWarn}>{warning.status}</span> {warning.source}:{" "}
                {warning.reason ?? "no reason recorded"}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Latest assessments</h2>
        {dashboard.assessments.length === 0 && <p className={muted}>No assessments stored.</p>}
        <ul className="grid list-none gap-4 p-0 sm:grid-cols-2">
          {dashboard.assessments.map((assessment) => (
            <li key={`${assessment.asset}-${assessment.horizon}`} className="rounded-lg border border-slate-800 p-3">
              <Link href={`/markets/${assessment.asset}`} className={link}>
                <strong>{assessment.asset}</strong>
              </Link>{" "}
              <span className={muted}>{assessment.horizon}</span>{" "}
              <span className={`${badge} ${
                assessment.direction === "bullish"
                  ? "border-emerald-600 text-emerald-400"
                  : assessment.direction === "bearish"
                    ? "border-amber-600 text-amber-400"
                    : ""
              }`}>
                {assessment.direction}
              </span>{" "}
              <span className={badge}>confidence: {assessment.confidence}</span>
              <p className="mt-1">{assessment.summary}</p>
            </li>
          ))}
        </ul>
      </div>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Key events</h2>
        {dashboard.events.length === 0 && <p className={muted}>No events yet.</p>}
        <ul className="list-disc pl-5">
          {dashboard.events.map((event, index) => (
            <li key={`${event.event_name}-${index}`}>
              {formatDate(event.scheduled_at)} · {event.currency} · {event.event_name} (
              {event.importance})
            </li>
          ))}
        </ul>
      </div>

      <div className={panel}>
        <h2 className="text-lg font-semibold">News</h2>
        {dashboard.news.length === 0 && <p className={muted}>No news yet.</p>}
        <ul className="list-disc pl-5">
          {dashboard.news.map((item) => (
            <li key={item.url}>
              <a href={item.url} target="_blank" rel="noreferrer" className={link}>
                {item.title}
              </a>{" "}
              <span className={muted}>{formatDate(item.published_at)}</span>
            </li>
          ))}
        </ul>
      </div>

      <Notice />
    </section>
  );
}
