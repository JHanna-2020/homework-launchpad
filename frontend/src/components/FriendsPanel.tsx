import { FormEvent, useCallback, useEffect, useState } from "react";
import { Cheers, Partner, addPartner, cheerPartner, getCheers, getInvite, listPartners, regenerateInvite, removePartner } from "../api";

const STATUS: Record<Partner["one_thing"], string> = {
  none: "Hasn't picked a one thing yet",
  pending: "Picked a one thing, still going",
  kept: "Did their one thing ✓",
};

/** Accountability partners. You see each other's effort (streak, minutes, one thing), never each other's work. */
export default function FriendsPanel({ onClose }: { onClose: () => void }) {
  const [code, setCode] = useState("");
  const [partners, setPartners] = useState<Partner[] | null>(null);
  const [cheers, setCheers] = useState<Cheers | null>(null);
  const [entered, setEntered] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const load = useCallback(async () => {
    try {
      const [inv, p, c] = await Promise.all([getInvite(), listPartners(), getCheers()]);
      setCode(inv.code);
      setPartners(p);
      setCheers(c);
    } catch (err) {
      setError((err as Error).message);
    }
  }, []);

  useEffect(() => {
    load();
    // A friend may have used your code while the tab was in the background.
    const onVisible = () => document.visibilityState === "visible" && load();
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [load]);

  async function add(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await addPartner(entered);
      setEntered("");
      await load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function act(fn: () => Promise<unknown>) {
    setError("");
    try {
      await fn();
      await load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="card">
      <h2>Accountability partners</h2>
      <p className="muted small-print">
        Link up with a friend. You'll see each other's streak, focus time, and whether you did your one thing. You will never see each
        other's assignments, courses, or notes.
      </p>

      {cheers && cheers.count_today > 0 && (
        <p className="cheered">👏 {cheers.from_names.join(", ")} cheered you on today.</p>
      )}

      <div className="invite">
        <span>
          Your invite code: <b>{code || "..."}</b>
        </span>
        <button
          className="secondary"
          onClick={() => {
            navigator.clipboard
              ?.writeText(code)
              .then(() => {
                setCopied(true);
                setTimeout(() => setCopied(false), 1500);
              })
              .catch(() => setError("Couldn't copy. Select the code and copy it by hand."));
          }}
        >
          {copied ? "Copied" : "Copy"}
        </button>
        <button
          className="link"
          title="Your current code stops working. Existing partners stay linked."
          onClick={() => act(async () => setCode((await regenerateInvite()).code))}
        >
          New code
        </button>
      </div>

      <p className="muted small-print">Your code works once. When a friend uses it, it's replaced, so send each friend a new one.</p>

      <form className="inline" onSubmit={add}>
        <input placeholder="Enter a friend's code" value={entered} onChange={(e) => setEntered(e.target.value)} required minLength={4} />
        <button type="submit" className="secondary">
          Link up
        </button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}

      {partners && partners.length === 0 && <p className="muted">No partners yet. Send your code to a friend, or enter theirs.</p>}
      <ul className="list">
        {(partners ?? []).map((p) => (
          <li key={p.user_id} className="partner">
            <div className="grow">
              <strong>{p.name}</strong>
              <div className="meta">
                <span className="pill">{p.streak} day streak</span>
                <span className="pill">{p.today_minutes} min today</span>
                <span className="pill">{p.steps_done} {p.steps_done === 1 ? "step" : "steps"} done</span>
              </div>
              <small className="muted">{STATUS[p.one_thing]}</small>
            </div>
            <button className="secondary" disabled={p.cheered_today} onClick={() => act(() => cheerPartner(p.user_id))}>
              {p.cheered_today ? "Cheered" : "👏 Cheer"}
            </button>
            <button className="link danger" onClick={() => act(() => removePartner(p.user_id))}>
              Remove
            </button>
          </li>
        ))}
      </ul>
      <button className="secondary" onClick={onClose}>
        Done
      </button>
    </section>
  );
}
