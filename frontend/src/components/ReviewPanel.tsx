import { useEffect, useState } from "react";
import { Review, ReviewWeek, getReview } from "../api";

function hours(m: number) {
  const h = Math.floor(m / 60);
  return h === 0 ? `${m} min` : `${h} h ${m % 60} min`;
}

function trend(now: number, before: number, unit: string, plural = unit + "s") {
  if (now === before) return `same as last week`;
  const diff = Math.abs(now - before);
  return `${diff} ${diff === 1 ? unit : plural} ${now > before ? "more" : "fewer"} than last week`;
}

function promises(w: ReviewWeek) {
  return w.promises_made === 0 ? "No promises yet" : `${w.promises_kept} of ${w.promises_made} kept`;
}

export default function ReviewPanel({ onClose }: { onClose: () => void }) {
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getReview().then(setReview).catch((e: Error) => setError(e.message));
  }, []);

  if (error || !review)
    return (
      <section className="card">
        {error ? <p className="error" role="alert">{error}</p> : <p className="muted">Loading your week...</p>}
        <button className="secondary" onClick={onClose}>Close</button>
      </section>
    );

  const { this_week: w, last_week: p, days } = review;
  const max = Math.max(30, ...days.map((d) => d.minutes));
  const best = days.reduce((a, b) => (b.minutes > a.minutes ? b : a), days[0]);
  const empty = w.minutes === 0 && w.steps_done === 0 && w.promises_made === 0;

  return (
    <section className="card week">
      <h2>Your week</h2>
      {empty ? (
        <p className="muted">Nothing logged in the last 7 days. One 10-minute session today starts the chart.</p>
      ) : (
        <>
          <ul className="week-chart" aria-label="Minutes focused per day, last 7 days">
            {days.map((d) => {
              const label = new Date(d.day + "T12:00:00").toLocaleDateString(undefined, { weekday: "short" });
              return (
                <li key={d.day} title={`${label}: ${d.minutes} min, ${d.steps_done} steps`}>
                  <span className="sr-only">{`${label}: ${d.minutes} minutes, ${d.steps_done} steps done`}</span>
                  <div className="col" aria-hidden="true">
                    <i style={{ height: `${Math.round((d.minutes / max) * 100)}%` }} className={d.day === best.day && d.minutes > 0 ? "best" : ""} />
                  </div>
                  <b aria-hidden="true">{label.slice(0, 2)}</b>
                </li>
              );
            })}
          </ul>
          <dl className="week-facts">
            <div>
              <dt>Focused</dt>
              <dd>{hours(w.minutes)}</dd>
              <small>{trend(w.minutes, p.minutes, "min", "min")}</small>
            </div>
            <div>
              <dt>Steps finished</dt>
              <dd>{w.steps_done}</dd>
              <small>{trend(w.steps_done, p.steps_done, "step")}</small>
            </div>
            <div>
              <dt>Days you showed up</dt>
              <dd>{w.active_days} of 7</dd>
              <small>{trend(w.active_days, p.active_days, "day")}</small>
            </div>
            <div>
              <dt>Daily promises</dt>
              <dd>{promises(w)}</dd>
              <small>last week: {promises(p).toLowerCase()}</small>
            </div>
          </dl>
        </>
      )}
      <button className="secondary" onClick={onClose}>Close</button>
    </section>
  );
}
