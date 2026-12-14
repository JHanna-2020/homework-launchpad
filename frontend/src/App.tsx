import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Assignment,
  RealityReport,
  Stats,
  StuckInsights as StuckData,
  getStuckInsights,
  createAssignment,
  getReality,
  getStats,
  hasToken,
  listAssignments,
  logFocus,
  logout,
} from "./api";
import AssignmentCard from "./components/AssignmentCard";
import AuthForm from "./components/AuthForm";
import FocusTimer from "./components/FocusTimer";
import StuckInsights from "./components/StuckInsights";
import TodayPlan from "./components/TodayPlan";

// How much homework time you can realistically give a day. Make this a setting later.
const DAILY_MINUTES = 90;

function Dashboard({ onLogout }: { onLogout: () => void }) {
  const [items, setItems] = useState<Assignment[] | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [reality, setReality] = useState<RealityReport | null>(null);
  const [stuckData, setStuckData] = useState<StuckData | null>(null);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [course, setCourse] = useState("");
  const [due, setDue] = useState("");
  const [timer, setTimer] = useState<{ label: string; assignmentId: number | null; stepId: number | null } | null>(null);

  const reload = useCallback(async () => {
    try {
      const [list, s, r, st] = await Promise.all([listAssignments(), getStats(), getReality(DAILY_MINUTES), getStuckInsights().catch(() => null)]);
      setStuckData(st);
      setItems(list);
      setStats(s);
      setReality(r);
    } catch (err) {
      setError((err as Error).message);
      if (!hasToken()) onLogout();
    }
  }, [onLogout]);

  useEffect(() => {
    reload();
  }, [reload]);

  const replace = (a: Assignment) => {
    setItems((cur) => cur && cur.map((x) => (x.id === a.id ? a : x)));
    Promise.all([getStats(), getReality(DAILY_MINUTES), getStuckInsights().catch(() => null)])
      .then(([s, r, st]) => {
        setStats(s);
        setReality(r);
        setStuckData(st);
      })
      .catch(() => {});
  };

  async function add(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await createAssignment({ title, course, due_at: due ? new Date(due).toISOString() : null });
      setTitle("");
      setCourse("");
      setDue("");
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  // The step planned earliest (overdue first) across open assignments, so "where do I start?" has an answer.
  function startMostUrgent() {
    const candidates = (items ?? [])
      .filter((a) => !a.done)
      .flatMap((a) => a.steps.filter((s) => !s.done && s.planned_for).map((s) => ({ a, s })))
      .sort((x, y) => x.s.planned_for!.localeCompare(y.s.planned_for!));
    const pick = candidates[0];
    setTimer(
      pick
        ? { label: pick.s.text, assignmentId: pick.a.id, stepId: pick.s.id }
        : { label: "Pick anything and just start", assignmentId: null, stepId: null },
    );
  }

  const open = (items ?? []).filter((a) => !a.done);
  const finished = (items ?? []).filter((a) => a.done);

  const card = (a: Assignment) => (
    <AssignmentCard
      key={a.id}
      a={a}
      reality={reality?.assignments[String(a.id)]}
      onChange={replace}
      onRemoved={reload}
      onError={setError}
      onStart={(label, assignmentId, stepId) => setTimer({ label, assignmentId, stepId })}
    />
  );

  return (
    <>
      {stats && (
        <div className="stats">
          <div>
            <b>{stats.streak}</b>
            <span>day streak</span>
          </div>
          <div>
            <b>{stats.today_minutes}</b>
            <span>min focused today</span>
          </div>
          <div>
            <b>{stats.steps_done}</b>
            <span>steps done</span>
          </div>
        </div>
      )}

      {stats && stats.calibration_samples >= 3 && (
        <p className="calibration">
          {stats.estimate_factor > 1.15
            ? `Your steps take about ${stats.estimate_factor}x your estimates. The reality check already accounts for that.`
            : stats.estimate_factor < 0.85
              ? `You finish steps faster than you guess (${stats.estimate_factor}x). Nice.`
              : "Your estimates are close to reality. Nice calibration."}
        </p>
      )}
      {stats && stats.calibration_samples < 3 && (
        <p className="calibration">Finish a few steps and log how long they took. The reality check learns your real pace.</p>
      )}

      <button className="big" onClick={startMostUrgent}>
        I don't know where to start. Give me 10 minutes.
      </button>

      <TodayPlan items={items ?? []} onStart={(label, assignmentId, stepId) => setTimer({ label, assignmentId, stepId })} />

      <StuckInsights data={stuckData} />

      <form className="card row" onSubmit={add}>
        <input placeholder="What's due? e.g. Verilog lab 3" value={title} onChange={(e) => setTitle(e.target.value)} required />
        <input placeholder="Course" value={course} onChange={(e) => setCourse(e.target.value)} />
        <input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" />
        <button type="submit">Add</button>
      </form>
      {error && <p className="error">{error}</p>}

      {items === null ? (
        <p className="muted">Loading...</p>
      ) : (
        <>
          <ul className="list">
            {open.map(card)}
            {open.length === 0 && <li className="empty">Nothing due. Add an assignment above.</li>}
          </ul>
          {finished.length > 0 && (
            <>
              <h3 className="muted">Finished</h3>
              <ul className="list">{finished.map(card)}</ul>
            </>
          )}
        </>
      )}

      {timer && (
        <FocusTimer
          label={timer.label}
          onLog={(m) => logFocus(m, timer.assignmentId, timer.stepId).then(reload).catch((e: Error) => setError(e.message))}
          onClose={() => setTimer(null)}
        />
      )}
    </>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(hasToken());
  const handleLogout = useCallback(() => setAuthed(false), []);

  return (
    <main>
      <header>
        <h1>Homework Launchpad</h1>
        {authed && (
          <button
            className="link"
            onClick={() => {
              logout();
              setAuthed(false);
            }}
          >
            Log out
          </button>
        )}
      </header>
      {authed ? <Dashboard onLogout={handleLogout} /> : <AuthForm onDone={() => setAuthed(true)} />}
    </main>
  );
}
