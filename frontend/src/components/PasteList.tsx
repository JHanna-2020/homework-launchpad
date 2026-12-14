import { FormEvent, useState } from "react";
import { importAssignments } from "../api";

const EXAMPLE = `Lab 4 due Fri 11:59pm
12/18 Data structures problem set 5
Midterm - Dec 9
Read chapter 7`;

/** Paste a list of assignments (a syllabus schedule, a class page): one per line, dates optional. */
export default function PasteList({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setDone("");
    try {
      const made = await importAssignments(text);
      setText("");
      setDone(`Added ${made.length} assignment${made.length === 1 ? "" : "s"}, each with steps.`);
      onAdded();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <button className="link week-link" onClick={() => setOpen(true)} aria-expanded="false">
        Paste a list of assignments
      </button>
    );
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Paste a list</h2>
      <p className="muted small-print">One assignment per line. Dates and times are picked up from the text (Fri, 12/18, Dec 9, tomorrow, 5pm); no date is fine. Late lines default to 11:59 pm.</p>
      <textarea
        rows={6}
        value={text}
        placeholder={EXAMPLE}
        aria-label="Assignments, one per line"
        onChange={(e) => setText(e.target.value)}
        required
      />
      {error && <p className="error" role="alert">{error}</p>}
      {done && <p className="muted small-print" role="status">{done}</p>}
      <div className="row-buttons">
        <button type="submit" disabled={busy || !text.trim()}>{busy ? "Adding..." : "Add them all"}</button>
        <button type="button" className="secondary" onClick={() => setOpen(false)}>Close</button>
      </div>
    </form>
  );
}
