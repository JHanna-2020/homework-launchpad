import { FormEvent, useState } from "react";
import { Assignment, addStep, breakDown, removeAssignment, removeStep, replan, setStepDone } from "../api";
import { dayLabel, dayDiff, dueLabel } from "../dates";

type Props = {
  a: Assignment;
  onChange: (a: Assignment) => void;
  onRemoved: () => void;
  onStart: (label: string, assignmentId: number) => void;
  onError: (msg: string) => void;
};

export default function AssignmentCard({ a, onChange, onRemoved, onStart, onError }: Props) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const done = a.steps.filter((s) => s.done).length;
  const due = a.due_at ? dueLabel(a.due_at) : null;

  const run = async (fn: () => Promise<Assignment>) => {
    try {
      onChange(await fn());
    } catch (e) {
      onError((e as Error).message);
    }
  };

  async function add(e: FormEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    await run(() => addStep(a.id, text.trim()));
    setText("");
  }

  const nextStep = a.steps.find((s) => !s.done);

  return (
    <li className={`assignment ${a.done ? "done" : ""}`}>
      <div className="head" onClick={() => setOpen(!open)}>
        <div className="grow">
          <strong>{a.title}</strong>
          <div className="meta">
            {a.course && <span className="pill">{a.course}</span>}
            {due && <span className={`pill ${due.urgent && !a.done ? "urgent" : ""}`}>{due.text}</span>}
            {a.steps.length > 0 && (
              <span className="muted">
                {done}/{a.steps.length} steps
              </span>
            )}
          </div>
          {a.steps.length > 0 && (
            <div className="bar small">
              <span style={{ width: `${(done / a.steps.length) * 100}%` }} />
            </div>
          )}
        </div>
        <span className="chev">{open ? "▾" : "▸"}</span>
      </div>

      {open && (
        <div className="body">
          {a.steps.length === 0 ? (
            <button onClick={() => run(() => breakDown(a.id))}>Break it into small steps</button>
          ) : (
            <ul className="steps">
              {a.steps.map((s) => (
                <li key={s.id} className={s.done ? "done" : ""}>
                  <input type="checkbox" checked={s.done} onChange={(e) => run(() => setStepDone(s.id, e.target.checked))} />
                  <span className="grow">{s.text}</span>
                  {s.planned_for && !s.done && (
                    <span className={`pill ${dayDiff(s.planned_for) < 0 ? "urgent" : ""}`}>{dayLabel(s.planned_for)}</span>
                  )}
                  <button className="link" aria-label="Delete step" onClick={() => run(() => removeStep(s.id))}>
                    ✕
                  </button>
                </li>
              ))}
            </ul>
          )}

          <form className="inline" onSubmit={add}>
            <input placeholder="Add your own step" value={text} onChange={(e) => setText(e.target.value)} />
            <button type="submit" className="secondary">
              Add
            </button>
          </form>

          <div className="actions">
            <button onClick={() => onStart(nextStep ? nextStep.text : a.title, a.id)}>Start 10 minutes</button>
            {a.steps.length > 0 && (
              <>
                <button className="secondary" onClick={() => run(() => replan(a.id))}>
                  Re-plan from today
                </button>
                <button className="secondary" onClick={() => run(() => breakDown(a.id, true))}>
                  Start over
                </button>
              </>
            )}
            <button
              className="link danger"
              onClick={async () => {
                try {
                  await removeAssignment(a.id);
                  onRemoved();
                } catch (e) {
                  onError((e as Error).message);
                }
              }}
            >
              Delete
            </button>
          </div>
        </div>
      )}
    </li>
  );
}
