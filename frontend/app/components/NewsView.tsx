import { Notice } from "./Notice";
import type { NewsItem } from "../../lib/types";

export function NewsView({ items }: { items: NewsItem[] | null }) {
  return (
    <section>
      <h1>News</h1>
      {items === null ? (
        <p className="muted">The API is not reachable.</p>
      ) : items.length === 0 ? (
        <p className="muted">No news stored.</p>
      ) : (
        <ul className="rows">
          {items.map((item) => (
            <li key={item.id}>
              <a href={item.url} target="_blank" rel="noreferrer">
                {item.title}
              </a>{" "}
              <span className="muted">{item.published_at ?? "undated"}</span>{" "}
              <span className={`badge ${item.validation_status === "valid" ? "ok" : "warn"}`}>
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
