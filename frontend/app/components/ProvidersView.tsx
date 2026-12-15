import { Notice } from "./Notice";
import { badge, badgeOk, badgeWarn, muted, panel } from "../../lib/ui";
import type { Providers } from "../../lib/types";

export function ProvidersView({ data }: { data: Providers | null }) {
  if (data === null) {
    return (
      <section>
        <h1 className="text-2xl font-bold">Providers</h1>
        <p className={muted}>The API is not reachable.</p>
        <Notice />
      </section>
    );
  }

  return (
    <section>
      <h1 className="text-2xl font-bold">Providers</h1>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Providers</h2>
        <ul className="divide-y divide-slate-800">
          {data.providers.map((provider) => (
            <li key={provider.name} className="py-2">
              <strong>{provider.name}</strong>{" "}
              {provider.key_configured ? (
                <span className={badgeOk}>key configured</span>
              ) : (
                <span className={badgeWarn}>no key</span>
              )}{" "}
              <span className={`${muted} text-sm`}>{provider.base_url}</span>{" "}
              <span className={`${muted} text-sm`}>
                limits: {JSON.stringify(provider.limits)}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className={panel}>
        <h2 className="text-lg font-semibold">Agent routes</h2>
        {data.agents.map((agent) => (
          <div key={agent.agent}>
            <h3 className="mt-2 font-semibold">{agent.agent}</h3>
            <ol className="list-decimal pl-5 text-sm">
              {agent.routes.map((route) => (
                <li key={`${route.provider}-${route.model}`}>
                  {route.provider}/{route.model}{" "}
                  {route.probe_mode !== null && <span className={badge}>{route.probe_mode}</span>}{" "}
                  {route.latency_ms !== null && (
                    <span className={muted}>{route.latency_ms} ms</span>
                  )}{" "}
                  {route.checked_at === null && <span className={muted}>not probed</span>}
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
