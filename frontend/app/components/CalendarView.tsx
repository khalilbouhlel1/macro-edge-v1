import { Notice } from "./Notice";
import { cell, muted, table } from "../../lib/ui";
import type { CalendarItem } from "../../lib/types";

function number(value: number | null): string {
  return value === null ? "-" : String(value);
}

export function CalendarView({ items }: { items: CalendarItem[] | null }) {
  return (
    <section>
      <h1 className="text-2xl font-bold">Calendar</h1>
      {items === null ? (
        <p className={muted}>The API is not reachable.</p>
      ) : items.length === 0 ? (
        <p className={muted}>No calendar events stored.</p>
      ) : (
        <table className={table}>
          <thead className="text-slate-400">
            <tr>
              <th className={cell}>When</th>
              <th className={cell}>Currency</th>
              <th className={cell}>Event</th>
              <th className={cell}>Importance</th>
              <th className={cell}>Actual</th>
              <th className={cell}>Forecast</th>
              <th className={cell}>Previous</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td className={cell}>{item.scheduled_at}</td>
                <td className={cell}>{item.currency}</td>
                <td className={cell}>{item.event_name}</td>
                <td className={cell}>{item.importance}</td>
                <td className={cell}>{number(item.actual)}</td>
                <td className={cell}>{number(item.forecast)}</td>
                <td className={cell}>{number(item.previous)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Notice />
    </section>
  );
}
