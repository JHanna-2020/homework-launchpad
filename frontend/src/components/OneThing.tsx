import { useState } from "react";
import { Assignment, Commitment, commitTo } from "../api";
import { dayDiff } from "../dates";

type Props = {
  commitment: Commitment | null;
  items: Assignment[];
  kept: number;
  made: number;
  onChange: (c: Commitment) => void;
  onStart: (label: string, assignmentId: number, stepId: number) => void;
  onError: (msg: string) => void;
};

/** One promise per day: pick the single step you'll do, and see whether you kept it. */
export default function OneThing({ commitment, items, kept, made, onChange, onStart, onError }: Props) {
  const [picking, setPicking] = useState(false);
  const [choice, setChoice] = useState("");

  const options = items
    .filter((a) => !a.done)
    .flatMap((a) => a.steps.filter((s) => !s.done).map((s) => ({ a, s })))
    .sort((x, y) => (x.s.planned_for ?? "9999").localeCompare(y.s.planned_for ?? "9999"));

  async function save() {
    if (!choice) return;
    try {
      onChange(await commitTo(Number(choice)));
      setPicking(false);
      setChoice("");
    } catch (e) {
      onError((e as Error).message);
    }
  }

  const history = made > 0 ? <p className="muted small-print">You've kept {kept} of {made} daily promises.</p> : null;

  if (commitment && commitment.done) {
    return (
      <section className="card one-thing kept">
        <h2>You did your one thing today. ✓</h2>
        <p className="muted small-print">
          {commitment.text} · {commitment.assignment_title}
        </p>
        {history}
      </section>
    );
  }

  if (commitment && !picking) {
    return (
      <section className="card one-thing">
        <h2>Your one thing today</h2>
        <p className="thing">
          <span className="mark">{commitment.text}</span>
        </p>
        <p className="muted small-print">{commitment.assignment_title}</p>
        <div className="actions">
          <button onClick={() => onStart(commitment.text, commitment.assignment_id, commitment.step_id)}>Start 10 minutes</button>
          <button className="link" onClick={() => setPicking(true)}>
            Pick a different one
          </button>
        </div>
        {history}
      </section>
    );
  }

  if (options.length === 0) return null;

  return (
    <section className="card one-thing">
      <h2>What's the one thing you'll do today?</h2>
      <p className="muted small-print">Just one step. Doing it counts, even if nothing else gets done.</p>
      <div className="inline">
        <select value={choice} onChange={(e) => setChoice(e.target.value)} aria-label="Step to commit to">
          <option value="">Choose a step...</option>
          {options.map(({ a, s }) => (
            <option key={s.id} value={s.id}>
              {s.text.length > 70 ? s.text.slice(0, 67) + "..." : s.text} ({a.title}
              {s.planned_for ? (dayDiff(s.planned_for) === 0 ? ", planned today" : dayDiff(s.planned_for) < 0 ? ", overdue" : "") : ""})
            </option>
          ))}
        </select>
        <button onClick={save} disabled={!choice}>
          I'll do this
        </button>
        {commitment && (
          <button
            className="link"
            onClick={() => {
              setPicking(false);
              setChoice("");
            }}
          >
            Cancel
          </button>
        )}
      </div>
      {history}
    </section>
  );
}
