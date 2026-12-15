import { Notice } from "./Notice";
import { badge, badgeOk, badgeWarn, link, muted } from "../../lib/ui";
import type { NewsItem } from "../../lib/types";

export function NewsView({ items }: { items: NewsItem[] | null }) {
  return (
    <section>
      <h1 className="text-2xl font-bold">News</h1>
      {items === null ? (
        <p className={muted}>The API is not reachable.</p>
      ) : items.length === 0 ? (
        <p className={muted}>No news stored.</p>
      ) : (
        <ul className="divide-y divide-slate-800">
          {items.map((item) => (
            <li key={item.id} className="py-2">
              <a href={item.url} target="_blank" rel="noreferrer" className={link}>
                {item.title}
              </a>{" "}
              <span className={`${muted} text-sm`}>{item.published_at ?? "undated"}</span>{" "}
              <span className={item.validation_status === "valid" ? badgeOk : badgeWarn}>
                {item.validation_status}
              </span>
            </li>
          ))}
        </ul>
      )}
      <Notice />
    </section>
  );
}
