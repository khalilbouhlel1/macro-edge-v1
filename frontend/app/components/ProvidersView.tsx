import { Notice } from "./Notice";
import type { Providers } from "../../lib/types";

export function ProvidersView({ data }: { data: Providers | null }) {
  if (data === null) {
    return (
      <section>
        <h1>Providers</h1>
        <p className="muted">The API is not reachable.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1>Providers</h1>

      <div className="panel">
        <h2>Providers</h2>
        <ul className="rows">
          {data.providers.map((provider) => (
            <li key={provider.name}>
              <strong>{provider.name}</strong>{" "}
              {provider.key_configured ? (
                <span className="badge ok">key configured</span>
              ) : (
                <span className="badge warn">no key</span>
              )}{" "}
              <span className="muted">{provider.base_url}</span>{" "}
              <span className="muted">limits: {JSON.stringify(provider.limits)}</span>
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h2>Agent routes</h2>
        {data.agents.map((agent) => (
          <div key={agent.agent}>
            <h3>{agent.agent}</h3>
            <ol>
              {agent.routes.map((route) => (
                <li key={`${route.provider}-${route.model}`}>
                  {route.provider}/{route.model}{" "}
                  {route.probe_mode !== null && (
                    <span className="badge">{route.probe_mode}</span>
                  )}{" "}
                  {route.latency_ms !== null && (
                    <span className="muted">{route.latency_ms} ms</span>
                  )}{" "}
                  {route.checked_at === null && <span className="muted">not probed</span>}
                </li>
              ))}
            </ol>
          </div>
        ))}
      </div>

      <Notice />
    </section>
  );
}
