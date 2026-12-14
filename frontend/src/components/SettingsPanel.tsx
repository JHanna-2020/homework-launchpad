import { useEffect, useState } from "react";
import { saveSettings } from "../api";

const PRESETS = [30, 45, 60, 90, 120, 180, 240];

function label(m: number) {
  const h = Math.floor(m / 60);
  const r = m % 60;
  return h === 0 ? `${r} min` : r === 0 ? `${h} h` : `${h} h ${r} min`;
}

type Props = { dailyMinutes: number; onSaved: (minutes: number) => void; onClose: () => void };

export default function SettingsPanel({ dailyMinutes, onSaved, onClose }: Props) {
  const [error, setError] = useState("");
  // Local value so the dropdown reflects the choice immediately; reverted if saving fails.
  const [value, setValue] = useState(dailyMinutes);
  useEffect(() => setValue(dailyMinutes), [dailyMinutes]);
  const options = PRESETS.includes(value) ? PRESETS : [...PRESETS, value].sort((a, b) => a - b);

  async function change(minutes: number) {
    const previous = value;
    setValue(minutes);
    setError("");
    try {
      const saved = await saveSettings(minutes);
      onSaved(saved.daily_minutes);
    } catch (err) {
      setValue(previous);
      setError((err as Error).message);
    }
  }

  return (
    <section className="card">
      <h2>Settings</h2>
      <label className="kind">
        Homework time I can realistically give per day
        <select value={value} onChange={(e) => change(Number(e.target.value))}>
          {options.map((m) => (
            <option key={m} value={m}>
              {label(m)}
            </option>
          ))}
        </select>
      </label>
      <p className="muted small-print">
        The reality check compares your remaining work with this budget. Be honest: it works best when it's a number you'd actually hit on a bad day.
      </p>
      {error && <p className="error">{error}</p>}
      <button className="secondary" onClick={onClose}>
        Done
      </button>
    </section>
  );
}
