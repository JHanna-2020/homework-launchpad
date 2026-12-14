import { FormEvent, useCallback, useEffect, useState } from "react";
import { Assignment, Stats, createAssignment, getStats, hasToken, listAssignments, logFocus, logout } from "./api";
import AssignmentCard from "./components/AssignmentCard";
import AuthForm from "./components/AuthForm";
import FocusTimer from "./components/FocusTimer";
import TodayPlan from "./components/TodayPlan";

function Dashboard({ onLogout }: { onLogout: () => void }) {
  const [items, setItems] = useState<Assignment[] | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [course, setCourse] = useState("");
  const [due, setDue] = useState("");
  const [timer, setTimer] = useState<{ label: string; assignmentId: number | null } | null>(null);

  const reload = useCallback(async () => {
    try {
      const [list, s] = await Promise.all([listAssignments(), getStats()]);
      setItems(list);
      setStats(s);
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
    getStats().then(setStats).catch(() => {});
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

  const open = (items ?? []).filter((a) => !a.done);
  const finished = (items ?? []).filter((a) => a.done);

  const card = (a: Assignment) => (
    <AssignmentCard
      key={a.id}
      a={a}
      onChange={replace}
      onRemoved={reload}
      onError={setError}
      onStart={(label, assignmentId) => setTimer({ label, assignmentId })}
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

      <button className="big" onClick={() => setTimer({ label: "Whatever's most overdue", assignmentId: null })}>
        I don't know where to start. Give me 10 minutes.
      </button>

      <TodayPlan items={items ?? []} onStart={(label, assignmentId) => setTimer({ label, assignmentId })} />

      <form className="card row" onSubmit={add}>
        <input placeholder="What's due?" value={title} onChange={(e) => setTitle(e.target.value)} required />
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
          onLog={(m) => logFocus(m, timer.assignmentId).then(reload).catch((e: Error) => setError(e.message))}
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
