import { Assignment } from "../api";
import { dayDiff } from "../dates";

type Props = {
  items: Assignment[];
  onStart: (label: string, assignmentId: number, stepId: number | null) => void;
};

/** Everything planned for today (or overdue), across all assignments. */
export default function TodayPlan({ items, onStart }: Props) {
  const due = items.filter((a) => !a.done).flatMap((a) =>
    a.steps.filter((s) => !s.done && s.planned_for && dayDiff(s.planned_for) <= 0).map((s) => ({ a, s })),
  );

  if (due.length === 0) return null;
  const shown = due.slice(0, 4);

  return (
    <section className="card today">
      <h2>Today's plan</h2>
      <ul className="steps">
        {shown.map(({ a, s }) => (
          <li key={s.id}>
            <span className="grow">
              {s.text}
              <small className="muted"> · {a.title}</small>
            </span>
            <button className="secondary" onClick={() => onStart(s.text, a.id, s.id)}>
              Start
            </button>
          </li>
        ))}
      </ul>
      {due.length > shown.length && <p className="muted more">+ {due.length - shown.length} more planned for today or earlier</p>}
    </section>
  );
}
