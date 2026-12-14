import { FormEvent, useEffect, useState } from "react";
import {
  Assignment,
  authenticate,
  createAssignment,
  hasToken,
  listAssignments,
  logout,
  removeAssignment,
  setDone,
} from "./api";

function AuthForm({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await authenticate(mode, email, password);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>{mode === "login" ? "Log in" : "Create account"}</h2>
      <input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <input
        type="password"
        placeholder="Password (8+ characters)"
        minLength={8}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
      />
      {error && <p className="error">{error}</p>}
      <button type="submit">{mode === "login" ? "Log in" : "Sign up"}</button>
      <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
        {mode === "login" ? "Need an account? Sign up" : "Have an account? Log in"}
      </button>
    </form>
  );
}

function Assignments({ onLogout }: { onLogout: () => void }) {
  const [items, setItems] = useState<Assignment[]>([]);
  const [title, setTitle] = useState("");
  const [course, setCourse] = useState("");
  const [due, setDue] = useState("");
  const [error, setError] = useState("");

  const reload = () =>
    listAssignments()
      .then(setItems)
      .catch((err: Error) => {
        setError(err.message);
        if (!hasToken()) onLogout();
      });

  useEffect(() => {
    reload();
  }, []);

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

  return (
    <>
      <form className="card row" onSubmit={add}>
        <input placeholder="What's due?" value={title} onChange={(e) => setTitle(e.target.value)} required />
        <input placeholder="Course" value={course} onChange={(e) => setCourse(e.target.value)} />
        <input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} />
        <button type="submit">Add</button>
      </form>
      {error && <p className="error">{error}</p>}
      <ul className="list">
        {items.map((a) => (
          <li key={a.id} className={a.done ? "done" : ""}>
            <input
              type="checkbox"
              checked={a.done}
              onChange={async (e) => {
                await setDone(a.id, e.target.checked);
                reload();
              }}
            />
            <span className="grow">
              <strong>{a.title}</strong>
              {a.course && <em> · {a.course}</em>}
              {a.due_at && <small> · due {new Date(a.due_at).toLocaleString()}</small>}
            </span>
            <button
              className="link"
              onClick={async () => {
                await removeAssignment(a.id);
                reload();
              }}
            >
              Delete
            </button>
          </li>
        ))}
        {items.length === 0 && <li className="empty">Nothing due. Add your first assignment above.</li>}
      </ul>
    </>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(hasToken());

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
      {authed ? <Assignments onLogout={() => setAuthed(false)} /> : <AuthForm onDone={() => setAuthed(true)} />}
    </main>
  );
}
