const DAY = 86_400_000;

/** "2026-12-14" -> local midnight Date (avoids the UTC shift of new Date("2026-12-14")). */
export function parseDay(s: string): Date {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function today(): Date {
  const n = new Date();
  return new Date(n.getFullYear(), n.getMonth(), n.getDate());
}

export function dayDiff(s: string): number {
  return Math.round((parseDay(s).getTime() - today().getTime()) / DAY);
}

export function dayLabel(s: string): string {
  const diff = dayDiff(s);
  if (diff < 0) return diff === -1 ? "Yesterday" : `${-diff} days ago`;
  if (diff === 0) return "Today";
  if (diff === 1) return "Tomorrow";
  return parseDay(s).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
}

export function dueLabel(iso: string): { text: string; urgent: boolean } {
  const due = new Date(iso);
  const days = Math.round((new Date(due.getFullYear(), due.getMonth(), due.getDate()).getTime() - today().getTime()) / DAY);
  const time = due.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (days < 0) return { text: `Overdue (${-days}d)`, urgent: true };
  if (days === 0) return { text: `Due today, ${time}`, urgent: true };
  if (days === 1) return { text: `Due tomorrow, ${time}`, urgent: true };
  return { text: `Due ${due.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}`, urgent: false };
}

/** Value for <input type="datetime-local"> at 11:59 pm, `days` from today. */
export function dueInDays(days: number): string {
  const d = today();
  d.setDate(d.getDate() + days);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T23:59`;
}

/** Days until the next Friday (a week away if today is Friday). */
export function daysToFriday(): number {
  const dow = new Date().getDay();
  return ((5 - dow + 7) % 7) || 7;
}
