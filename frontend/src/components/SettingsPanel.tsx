import { FormEvent, useEffect, useState } from "react";
import { Settings, exportData, saveSettings } from "../api";

const PRESETS = [30, 45, 60, 90, 120, 180, 240];

function label(m: number) {
  const h = Math.floor(m / 60);
  const r = m % 60;
  return h === 0 ? `${r} min` : r === 0 ? `${h} h` : `${h} h ${r} min`;
}

type Props = { settings: Settings; onSaved: (saved: Settings) => void; onClose: () => void };

export default function SettingsPanel({ settings, onSaved, onClose }: Props) {
  const dailyMinutes = settings.daily_minutes;
  const [error, setError] = useState("");
  // Local value so the dropdown reflects the choice immediately; reverted if saving fails.
  const [value, setValue] = useState(dailyMinutes);
  useEffect(() => setValue(dailyMinutes), [dailyMinutes]);
  const [name, setName] = useState(settings.display_name);
  const [nameSaved, setNameSaved] = useState(false);
  useEffect(() => setName(settings.display_name), [settings.display_name]);
  const options = PRESETS.includes(value) ? PRESETS : [...PRESETS, value].sort((a, b) => a - b);

  async function change(minutes: number) {
    const previous = value;
    setValue(minutes);
    setError("");
    setNameSaved(false);
    try {
      onSaved(await saveSettings({ daily_minutes: minutes }));
    } catch (err) {
      setValue(previous);
      setError((err as Error).message);
    }
  }

  async function saveName(e: FormEvent) {
    e.preventDefault();
    setError("");
    setNameSaved(false);
    try {
      const saved = await saveSettings({ display_name: name });
      setName(saved.display_name);
      setNameSaved(true);
      onSaved(saved);
    } catch (err) {
      setNameSaved(false);
      setError((err as Error).message);
    }
  }

  async function download() {
    setError("");
    try {
      const blob = new Blob([JSON.stringify(await exportData(), null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const d = new Date();
      const day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      a.download = `homework-launchpad-${day}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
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
      <form className="row" onSubmit={saveName}>
        <label className="kind">
          Name your friends see
          <input
            value={name}
            maxLength={24}
            onChange={(e) => {
              setName(e.target.value);
              setNameSaved(false);
            }}
          />
        </label>
        <button className="secondary" type="submit" disabled={name.split(/\s+/).filter(Boolean).join(" ") === settings.display_name}>
          Save name
        </button>
      </form>
      {nameSaved && <p className="muted small-print" role="status">Saved. Partners see you as {settings.display_name}.</p>}
      <div>
        <button className="secondary" onClick={download}>Download my data</button>
        <p className="muted small-print">Your assignments, steps, focus time and promises as a JSON file. It never includes your password or your friends.</p>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="secondary" onClick={onClose}>
        Done
      </button>
    </section>
  );
}
