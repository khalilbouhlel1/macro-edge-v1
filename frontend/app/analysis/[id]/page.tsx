import { AnalysisView } from "../../components/AnalysisView";
import { serverGet } from "../../../lib/api";
import type { AgentRunItem, DebateRoundItem, RunDetail } from "../../../lib/types";

export default async function AnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const run = await serverGet<RunDetail>(`/analysis/${id}`);
  const agents = run ? await serverGet<AgentRunItem[]>(`/analysis/${id}/agents`) : null;
  const debate = run ? await serverGet<DebateRoundItem[]>(`/analysis/${id}/debate`) : null;
  return <AnalysisView run={run} agents={agents} debate={debate} />;
}
