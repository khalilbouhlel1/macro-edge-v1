import { Notice } from "./Notice";
import type { CalendarItem } from "../../lib/types";

function number(value: number | null): string {
  return value === null ? "-" : String(value);
}

export function CalendarView({ items }: { items: CalendarItem[] | null }) {
  return (
    <section>
      <h1>Calendar</h1>
      {items === null ? (
        <p className="muted">The API is not reachable.</p>
      ) : items.length === 0 ? (
        <p className="muted">No calendar events stored.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>Currency</th>
              <th>Event</th>
              <th>Importance</th>
              <th>Actual</th>
              <th>Forecast</th>
              <th>Previous</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>{item.scheduled_at}</td>
                <td>{item.currency}</td>
                <td>{item.event_name}</td>
                <td>{item.importance}</td>
                <td>{number(item.actual)}</td>
                <td>{number(item.forecast)}</td>
                <td>{number(item.previous)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <Notice />
    </section>
  );
}
