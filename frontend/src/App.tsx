import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  Assignment,
  Commitment,
  RealityReport,
  Settings,
  Stats,
  StuckInsights as StuckData,
  getStuckInsights,
  createAssignment,
  getCommitment,
  getReality,
  getSettings,
  getStats,
  hasToken,
  listAssignments,
  logFocus,
  logout,
} from "./api";
import AssignmentCard from "./components/AssignmentCard";
import AuthForm from "./components/AuthForm";
import FocusTimer from "./components/FocusTimer";
import PasteList from "./components/PasteList";
import Welcome from "./components/Welcome";
import StuckInsights from "./components/StuckInsights";
import FriendsPanel from "./components/FriendsPanel";
import OneThing from "./components/OneThing";
import SettingsPanel from "./components/SettingsPanel";
import ReviewPanel from "./components/ReviewPanel";
import { dueInDays, daysToFriday } from "./dates";
import TodayPlan from "./components/TodayPlan";

type Panel = "settings" | "friends" | null;

function Dashboard({ onLogout, panel, onClosePanel }: { onLogout: () => void; panel: Panel; onClosePanel: () => void }) {
  const [items, setItems] = useState<Assignment[] | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [showWeek, setShowWeek] = useState(false);
  const titleInput = useRef<HTMLInputElement>(null);
  const [reality, setReality] = useState<RealityReport | null>(null);
  const [stuckData, setStuckData] = useState<StuckData | null>(null);
  const [commitment, setCommitment] = useState<Commitment | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [course, setCourse] = useState("");
  const [due, setDue] = useState("");
  const [timer, setTimer] = useState<{ label: string; assignmentId: number | null; stepId: number | null } | null>(null);

  const reload = useCallback(async () => {
    try {
      const [list, s, r, c, loadedSettings, st] = await Promise.all([
        listAssignments(),
        getStats(),
        getReality(),
        getCommitment(),
        getSettings(),
        getStuckInsights().catch(() => null),
      ]);
      setStuckData(st);
      setItems(list);
      setStats(s);
      setReality(r);
      setCommitment(c);
      setSettings(loadedSettings);
    } catch (err) {
      setError((err as Error).message);
      if (!hasToken()) onLogout();
    }
  }, [onLogout]);

  useEffect(() => {
    reload();
  }, [reload]);

  // Coming back to the tab (e.g. after midnight) refreshes "today" and today's plan.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") reload();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [reload]);


  const replace = (a: Assignment) => {
    setItems((cur) => cur && cur.map((x) => (x.id === a.id ? a : x)));
    Promise.all([getStats(), getReality(), getCommitment(), getStuckInsights().catch(() => null)])
      .then(([s, r, c, st]) => {
        setStats(s);
        setReality(r);
        setCommitment(c);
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
      titleInput.current?.focus();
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
      {panel === "settings" && settings !== null && (
        <SettingsPanel
          settings={settings}
          onSaved={(saved) => {
            const budgetChanged = saved.daily_minutes !== settings.daily_minutes;
            setSettings(saved);
            if (budgetChanged) getReality().then(setReality).catch((e: Error) => setError(e.message));
          }}
          onClose={onClosePanel}
        />
      )}

      {panel === "friends" && <FriendsPanel onClose={onClosePanel} />}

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
      {stats && (items?.length ?? 0) > 0 && (
        <button className="link week-link" aria-expanded={showWeek} onClick={() => setShowWeek((v) => !v)}>
          {showWeek ? "Hide your week" : "See your week"}
        </button>
      )}
      {showWeek && <ReviewPanel onClose={() => setShowWeek(false)} />}

      {items !== null && items.length === 0 && <Welcome onAdded={reload} onError={setError} />}

      <OneThing
        commitment={commitment}
        items={items ?? []}
        kept={stats?.commitments_kept ?? 0}
        made={stats?.commitments_made ?? 0}
        onChange={(c) => {
          setCommitment(c);
          getStats().then(setStats).catch(() => {});
        }}
        onStart={(label, assignmentId, stepId) => setTimer({ label, assignmentId, stepId })}
        onError={setError}
      />

      {(items?.length ?? 0) > 0 && (
        <button className="big" onClick={startMostUrgent}>
          I don't know where to start. Give me 10 minutes.
        </button>
      )}

      <TodayPlan items={items ?? []} onStart={(label, assignmentId, stepId) => setTimer({ label, assignmentId, stepId })} />

      <StuckInsights data={stuckData} />

      <form className="card row" onSubmit={add}>
        <input ref={titleInput} placeholder="What's due? e.g. Verilog lab 3" aria-label="Assignment title" value={title} onChange={(e) => setTitle(e.target.value)} required />
        <input placeholder="Course" aria-label="Course" value={course} onChange={(e) => setCourse(e.target.value)} />
        <input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" />
        <button type="submit">Add</button>
        <div className="chips" role="group" aria-label="Quick due dates">
          {[
            ["Tomorrow", 1],
            ["In 3 days", 3],
            ["Friday", daysToFriday()],
            ["In a week", 7],
          ].map(([label, n]) => (
            <button key={label} type="button" className="chip" onClick={() => setDue(dueInDays(n as number))}>
              {label}
            </button>
          ))}
        </div>
      </form>
      <PasteList onAdded={reload} />
      {error && items !== null && <p className="error" role="alert">{error}</p>}

      {items === null ? (
        error ? (
          <div className="load-error" role="alert">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => {
                setError("");
                reload();
              }}
            >
              Try again
            </button>
          </div>
        ) : (
          <SlowLoad />
        )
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

// The free host puts the server to sleep when idle, so the first load can take ~30s. Say so instead of looking frozen.
function SlowLoad() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(t);
  }, []);
  return (
    <p className="muted" role="status">
      {slow ? "Waking up the server. The first load after a while can take up to 30 seconds." : "Loading..."}
    </p>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(hasToken());
  const [panel, setPanel] = useState<Panel>(null);
  const handleLogout = useCallback(() => setAuthed(false), []);

  return (
    <main id="main">
      <a className="skip" href="#main">Skip to content</a>
      <header>
        <h1>Homework Launchpad</h1>
        {authed && (
          <div>
            <button className="link" onClick={() => setPanel((p) => (p === "friends" ? null : "friends"))}>
              Friends
            </button>
            <button className="link" onClick={() => setPanel((p) => (p === "settings" ? null : "settings"))}>
              Settings
            </button>
            <button
              className="link"
              onClick={() => {
                logout();
                setPanel(null);
                setAuthed(false);
              }}
            >
              Log out
            </button>
          </div>
        )}
      </header>
      {authed ? <Dashboard onLogout={handleLogout} panel={panel} onClosePanel={() => setPanel(null)} /> : <AuthForm onDone={() => setAuthed(true)} />}
    </main>
  );
}
