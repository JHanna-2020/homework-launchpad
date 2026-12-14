import { STUCK_LABELS, StuckInsights as Data, StuckReason } from "../api";

export default function StuckInsights({ data }: { data: Data | null }) {
  if (!data || data.total === 0) return null;
  const rows = (Object.keys(STUCK_LABELS) as StuckReason[])
    .filter((r) => data.by_reason[r] > 0)
    .sort((x, y) => data.by_reason[y] - data.by_reason[x]);
  return (
    <section className="card insights">
      <h3>What gets you stuck</h3>
      <ul>
        {rows.map((r) => (
          <li key={r}>
            <span className="label">{STUCK_LABELS[r]}</span>
            <div className="bar">
              <span style={{ width: `${(data.by_reason[r] / data.total) * 100}%` }} />
            </div>
            <b>{data.by_reason[r]}</b>
          </li>
        ))}
      </ul>
      <p className="muted">{data.tip}</p>
    </section>
  );
}
