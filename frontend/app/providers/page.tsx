import { ProvidersView } from "../components/ProvidersView";
import { serverGet } from "../../lib/api";
import type { Providers } from "../../lib/types";

export default async function ProvidersPage() {
  const data = await serverGet<Providers>("/providers");
  return <ProvidersView data={data} />;
}
