import { useEffect, useRef, useState } from "react";

type Props = {
  label: string;
  minutes?: number;
  onLog: (minutes: number) => void;
  onClose: () => void;
};

/** The "just start" timer. Logs the time you actually worked, even if you stop early. */
export default function FocusTimer({ label, minutes = 10, onLog, onClose }: Props) {
  const total = minutes * 60;
  const [left, setLeft] = useState(total);
  const logged = useRef(false);

  const finish = (secondsWorked: number) => {
    if (logged.current) return;
    logged.current = true;
    const m = Math.floor(secondsWorked / 60);
    if (m >= 1) onLog(m);
    onClose();
  };

  useEffect(() => {
    const id = setInterval(() => setLeft((l) => Math.max(0, l - 1)), 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (left === 0) finish(total);
  }, [left]);

  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  const pct = ((total - left) / total) * 100;

  return (
    <div className="overlay" role="dialog" aria-label="Focus timer">
      <div className="timer">
        <p className="muted">Just {minutes} minutes. You can stop after.</p>
        <h2>{label}</h2>
        <div className="clock">
          {mm}:{ss}
        </div>
        <div className="bar">
          <span style={{ width: `${pct}%` }} />
        </div>
        <button onClick={() => finish(total - left)}>{total - left >= 60 ? "Done for now" : "Cancel"}</button>
      </div>
    </div>
  );
}
