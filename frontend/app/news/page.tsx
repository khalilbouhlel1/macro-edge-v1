import { NewsView } from "../components/NewsView";
import { serverGet } from "../../lib/api";
import type { NewsItem } from "../../lib/types";

export default async function NewsPage() {
  const items = await serverGet<NewsItem[]>("/news?limit=100");
  return <NewsView items={items} />;
}
