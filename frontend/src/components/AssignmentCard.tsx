import { FormEvent, useState } from "react";
import { Assignment, Reality, addStep, breakDown, removeAssignment, removeStep, replan, reportStuck, setActual, setEstimate, setStepDone, STUCK_LABELS, StuckReason } from "../api";
import { dayLabel, dayDiff, dueLabel } from "../dates";

type Props = {
  a: Assignment;
  onChange: (a: Assignment) => void;
  onRemoved: () => void;
  reality?: Reality;
  onStart: (label: string, assignmentId: number, stepId: number | null) => void;
  onError: (msg: string) => void;
};

const KIND_LABELS: Record<string, string> = {
  coding: "Coding / programming",
  hardware: "Hardware / circuits / FPGA",
  debugging: "Debugging",
  lab_report: "Lab report",
  problem_set: "Problem set",
  exam: "Exam study",
  group: "Group project",
  reading: "Reading",
  presentation: "Presentation",
  discussion: "Discussion post",
  writing: "Essay / paper",
  project: "Other project",
};

const VERDICT_LABEL: Record<string, string> = {
  ok: "On track",
  tight: "Tight",
  unrealistic: "Won't fit",
  overdue: "Overdue",
};

function KindPicker({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <label className="kind">
      Type
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Auto-detect</option>
        {Object.entries(KIND_LABELS).map(([k, label]) => (
          <option key={k} value={k}>
            {label}
          </option>
        ))}
      </select>
    </label>
  );
}

export default function AssignmentCard({ a, reality, onChange, onRemoved, onStart, onError }: Props) {
  const [open, setOpen] = useState(false);
  const [asking, setAsking] = useState<number | null>(null);
  const [actual, setActualText] = useState("");
  const [kind, setKind] = useState("");
  const [text, setText] = useState("");
  const [stuckOn, setStuckOn] = useState<number | null>(null);
  const [rescue, setRescue] = useState("");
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

  async function stuck(stepId: number, reason: StuckReason) {
    setStuckOn(null);
    try {
      const res = await reportStuck(stepId, reason);
      setRescue(res.message);
      onChange(res.assignment);
    } catch (e) {
      onError((e as Error).message);
    }
  }

  const nextStep = a.steps.find((s) => !s.done);

  return (
    <li className={`assignment ${a.done ? "done" : ""} v-${a.done ? "done" : (reality?.verdict ?? "none")}`}>
      <div className="head" onClick={() => setOpen(!open)}>
        <div className="grow">
          <strong>{a.title}</strong>
          <div className="meta">
            {a.course && <span className="pill">{a.course}</span>}
            {due && <span className={`pill ${due.urgent && !a.done ? "urgent" : ""}`}>{due.text}</span>}
            {reality && VERDICT_LABEL[reality.verdict] && !a.done && (
              <span className={`pill verdict-${reality.verdict}`}>{VERDICT_LABEL[reality.verdict]}</span>
            )}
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
          {reality && !a.done && reality.verdict !== "done" && (
            <p className={`reality verdict-${reality.verdict}`}>
              <b>Reality check:</b> {reality.message}
            </p>
          )}
          {rescue && (
            <p className="rescue">
              {rescue}{" "}
              <button className="link" onClick={() => setRescue("")}>
                Got it
              </button>
            </p>
          )}
          {a.steps.length === 0 ? (
            <div className="actions">
              <button onClick={() => run(() => breakDown(a.id, false, kind))}>Break it into small steps</button>
              <KindPicker value={kind} onChange={setKind} />
            </div>
          ) : (
            <ul className="steps">
              {a.steps.map((s) => (
                <li key={s.id} className={s.done ? "done" : ""}>
                  <input
                    type="checkbox"
                    checked={s.done}
                    onChange={async (e) => {
                      const checked = e.target.checked;
                      try {
                        const updated = await setStepDone(s.id, checked);
                        onChange(updated);
                        // Ask only if nothing was recorded yet (the timer may already have logged time).
                        const fresh = updated.steps.find((x) => x.id === s.id);
                        if (checked && fresh && fresh.actual_minutes == null) {
                          setAsking(s.id);
                          setActualText(String(s.estimate_minutes));
                        }
                      } catch (err) {
                        onError((err as Error).message);
                      }
                    }}
                  />
                  <span className="grow">{s.text}</span>
                  <label className="est" title="Estimated minutes">
                    <input
                      type="number"
                      min={1}
                      max={600}
                      defaultValue={s.estimate_minutes}
                      key={s.estimate_minutes}
                      disabled={s.done}
                      onBlur={(e) => {
                        const v = Number(e.target.value);
                        if (v >= 1 && v <= 600 && v !== s.estimate_minutes) run(() => setEstimate(s.id, v));
                      }}
                    />
                    m
                  </label>
                  {s.planned_for && !s.done && (
                    <span className={`pill ${dayDiff(s.planned_for) < 0 ? "urgent" : ""}`}>{dayLabel(s.planned_for)}</span>
                  )}
                  {!s.done && (
                    <button className="link stuck-btn" onClick={() => setStuckOn(stuckOn === s.id ? null : s.id)}>
                      Stuck?
                    </button>
                  )}
                  <button className="link" aria-label="Delete step" onClick={() => run(() => removeStep(s.id))}>
                    ✕
                  </button>
                  {stuckOn === s.id && (
                    <div className="ask stuck-pick">
                      <span>What's in the way?</span>
                      {(Object.keys(STUCK_LABELS) as StuckReason[]).map((r) => (
                        <button key={r} type="button" className="secondary" onClick={() => stuck(s.id, r)}>
                          {STUCK_LABELS[r]}
                        </button>
                      ))}
                    </div>
                  )}
                  {asking === s.id && (
                    <form
                      className="ask"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        const v = Number(actual);
                        setAsking(null);
                        if (v >= 1) await run(() => setActual(s.id, v));
                      }}
                    >
                      <span>How long did it really take?</span>
                      <input type="number" min={1} max={1000} value={actual} onChange={(e) => setActualText(e.target.value)} autoFocus />
                      <span>min</span>
                      <button type="submit">Save</button>
                      <button type="button" className="link" onClick={() => setAsking(null)}>
                        Skip
                      </button>
                    </form>
                  )}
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
            <button onClick={() => onStart(nextStep ? nextStep.text : a.title, a.id, nextStep ? nextStep.id : null)}>Start 10 minutes</button>
            {a.steps.length > 0 && (
              <>
                <button className="secondary" onClick={() => run(() => replan(a.id))}>
                  Re-plan from today
                </button>
                <button className="secondary" onClick={() => run(() => breakDown(a.id, true, kind))}>
                  Redo unfinished steps
                </button>
                <KindPicker value={kind} onChange={setKind} />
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
