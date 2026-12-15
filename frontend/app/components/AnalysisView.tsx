import { Notice } from "./Notice";
import { RunProgress } from "./RunProgress";
import { badge, badgeOk, badgeWarn, cell, muted, panel, table } from "../../lib/ui";
import type { AgentRunItem, DebateRoundItem, RunDetail } from "../../lib/types";

export function AnalysisView({
  run,
  agents,
  debate,
}: {
  run: RunDetail | null;
  agents: AgentRunItem[] | null;
  debate: DebateRoundItem[] | null;
}) {
  if (run === null) {
    return (
      <section>
        <h1 className="text-2xl font-bold">Analysis</h1>
        <p className={muted}>Run not found, or the API is not reachable.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">Analysis {run.id.slice(0, 8)}</h1>
      <RunProgress runId={run.id} initialStatus={run.status} />

      {run.degraded && (
        <p className="text-amber-400">
          degraded: {run.degraded_reasons.join("; ") || "no reason stored"}
        </p>
      )}
      {run.error !== null && <p className="text-amber-400">error: {run.error}</p>}
      {run.warnings.map((warning) => (
        <p key={warning} className="text-amber-400">
          {warning}
        </p>
      ))}

      <div className={panel}>
        <h2 className="text-lg font-semibold">Agent activity</h2>
        {agents === null ? (
          <p className={muted}>Agent runs unavailable.</p>
        ) : agents.length === 0 ? (
          <p className={muted}>No agent calls recorded yet.</p>
        ) : (
          <table className={table}>
            <thead className="text-slate-400">
              <tr>
                <th className={cell}>Agent</th>
                <th className={cell}>Provider / model</th>
                <th className={cell}>Route</th>
                <th className={cell}>Fallback reason</th>
                <th className={cell}>Tokens</th>
                <th className={cell}>Latency</th>
                <th className={cell}>Status</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((agent) => (
                <tr key={agent.id}>
                  <td className={cell}>{agent.agent_key}</td>
                  <td className={cell}>
                    {agent.provider ?? "-"}/{agent.model ?? "-"}
                  </td>
                  <td className={cell}>{agent.route_index ?? "-"}</td>
                  <td className={cell}>{agent.fallback_reason ?? "-"}</td>
                  <td className={cell}>
                    {agent.prompt_tokens}+{agent.completion_tokens}
                  </td>
                  <td className={cell}>{agent.latency_ms !== null ? `${agent.latency_ms} ms` : "-"}</td>
                  <td className={cell}>
                    <span className={agent.status === "ok" ? badgeOk : badgeWarn}>
                      {agent.status}
                    </span>
                    {agent.error !== null && (
                      <p className={`${muted} text-xs`}>{agent.error}</p>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Debate</h2>
        {debate === null || debate.length === 0 ? (
          <p className={muted}>No debate stored yet.</p>
        ) : (
          debate.map((round) => (
            <div key={round.round_number}>
              <h3 className="mt-2 font-semibold">Round {round.round_number}</h3>
              <ul className="grid list-none gap-4 p-0 sm:grid-cols-2">
                {round.messages.map((message) => (
                  <li key={message.id} className="rounded-lg border border-slate-800 p-3">
                    <strong>{message.role}</strong>{" "}
                    <span className={badge}>{message.resolution_state}</span>{" "}
                    {message.severity !== null && <span className={badgeWarn}>{message.severity}</span>}
                    <p className="mt-1">
                      {message.claim ?? message.limitation ?? message.evidence.join(", ")}
                    </p>
                    {message.required_action !== null && (
                      <p className={`${muted} text-sm`}>Required: {message.required_action}</p>
                    )}
                    {message.outcome !== null && (
                      <p className={`${muted} text-sm`}>Outcome: {message.outcome}</p>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))
        )}
      </div>

      <Notice />
    </section>
  );
}
