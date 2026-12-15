import { AssetView } from "../../components/AssetView";
import { serverGet } from "../../../lib/api";
import type { Assessment, AssetInfo } from "../../../lib/types";

export default async function MarketPage({
  params,
  searchParams,
}: {
  params: Promise<{ symbol: string }>;
  searchParams: Promise<{ horizon?: string }>;
}) {
  const { symbol } = await params;
  const { horizon } = await searchParams;
  const upper = symbol.toUpperCase();
  const assets = await serverGet<AssetInfo[]>("/assets");
  const name = assets?.find((asset) => asset.symbol === upper)?.name ?? null;
  const assessments = (await serverGet<Assessment[]>(`/assets/${upper}/analysis`)) ?? [];
  return (
    <AssetView
      symbol={upper}
      name={name}
      assessments={assessments}
      selectedHorizon={horizon ?? null}
    />
  );
}
