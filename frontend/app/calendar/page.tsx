import { CalendarView } from "../components/CalendarView";
import { serverGet } from "../../lib/api";
import type { CalendarItem } from "../../lib/types";

export default async function CalendarPage() {
  const items = await serverGet<CalendarItem[]>("/calendar?limit=100");
  return <CalendarView items={items} />;
}
