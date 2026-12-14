import { useState } from "react";
import { breakDown, createAssignment } from "../api";

const EXAMPLES = [
  { title: "Digital logic lab 3: 4-bit adder", course: "ECEN 2350", days: 5 },
  { title: "Data structures problem set 4", course: "CSCE 2110", days: 4 },
  { title: "Operating systems midterm", course: "CSCE 3600", days: 9 },
];

/** Shown to brand-new accounts: what this does in three lines, and a one-click example. */
export default function Welcome({ onAdded, onError }: { onAdded: () => void; onError: (m: string) => void }) {
  const [busy, setBusy] = useState(false);

  async function tryExample(e: (typeof EXAMPLES)[number]) {
    setBusy(true);
    try {
      const due = new Date(Date.now() + e.days * 86_400_000);
      due.setHours(23, 59, 0, 0);
      const a = await createAssignment({ title: e.title, course: e.course, due_at: due.toISOString() });
      await breakDown(a.id);
      onAdded();
    } catch (err) {
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card welcome" aria-labelledby="welcome-title">
      <h2 id="welcome-title">Start here</h2>
      <ol>
        <li>
          <b>Add what's due.</b> A title and a due date is enough.
        </li>
        <li>
          <b>Get small steps.</b> Each assignment is split into steps of 10 to 45 minutes and spread across the days you have.
        </li>
        <li>
          <b>Press start.</b> Work for ten minutes. You can stop after, and your real pace trains the reality check.
        </li>
      </ol>
      <p className="muted small-print">Want to see how it works first? Add a sample assignment, then delete it any time:</p>
      <div className="examples">
        {EXAMPLES.map((e) => (
          <button key={e.title} className="secondary" disabled={busy} onClick={() => tryExample(e)}>
            {e.title}
          </button>
        ))}
      </div>
    </section>
  );
}
