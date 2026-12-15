import { DashboardView } from "./components/DashboardView";
import { RunLauncher } from "./components/RunLauncher";
import { serverGet } from "../lib/api";
import type { Dashboard } from "../lib/types";

export default async function Home() {
  const dashboard = await serverGet<Dashboard>("/dashboard");
  return (
    <>
      <DashboardView dashboard={dashboard} />
      <RunLauncher />
    </>
  );
}
