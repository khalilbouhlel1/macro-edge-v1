import { Notice } from "./Notice";
import { RunProgress } from "./RunProgress";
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
        <h1>Analysis</h1>
        <p className="muted">Run not found, or the API is not reachable.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1>Analysis {run.id.slice(0, 8)}</h1>
      <RunProgress runId={run.id} initialStatus={run.status} />

      {run.degraded && (
        <p className="badge warn">degraded: {run.degraded_reasons.join("; ") || "no reason stored"}</p>
      )}
      {run.error !== null && <p className="badge warn">error: {run.error}</p>}
      {run.warnings.map((warning) => (
        <p key={warning} className="badge warn">
          {warning}
        </p>
      ))}

      <div className="panel">
        <h2>Agent activity</h2>
        {agents === null ? (
          <p className="muted">Agent runs unavailable.</p>
        ) : agents.length === 0 ? (
          <p className="muted">No agent calls recorded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Provider / model</th>
                <th>Route</th>
                <th>Fallback reason</th>
                <th>Tokens</th>
                <th>Latency</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((agent) => (
                <tr key={agent.id}>
                  <td>{agent.agent_key}</td>
                  <td>
                    {agent.provider ?? "-"}/{agent.model ?? "-"}
                  </td>
                  <td>{agent.route_index ?? "-"}</td>
                  <td>{agent.fallback_reason ?? "-"}</td>
                  <td>
                    {agent.prompt_tokens}+{agent.completion_tokens}
                  </td>
                  <td>{agent.latency_ms !== null ? `${agent.latency_ms} ms` : "-"}</td>
                  <td>
                    <span className={`badge ${agent.status === "ok" ? "ok" : "warn"}`}>
                      {agent.status}
                    </span>
                    {agent.error !== null && <p className="muted">{agent.error}</p>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <h2>Debate</h2>
        {debate === null || debate.length === 0 ? (
          <p className="muted">No debate stored yet.</p>
        ) : (
          debate.map((round) => (
            <div key={round.round_number}>
              <h3>Round {round.round_number}</h3>
              <ul className="cards">
                {round.messages.map((message) => (
                  <li key={message.id} className="card">
                    <strong>{message.role}</strong>{" "}
                    <span className="badge">{message.resolution_state}</span>{" "}
                    {message.severity !== null && (
                      <span className="badge warn">{message.severity}</span>
                    )}
                    <p>{message.claim ?? message.limitation ?? message.evidence.join(", ")}</p>
                    {message.required_action !== null && (
                      <p className="muted">Required: {message.required_action}</p>
                    )}
                    {message.outcome !== null && (
                      <p className="muted">Outcome: {message.outcome}</p>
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
