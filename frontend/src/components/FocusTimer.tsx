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
  // Count from wall-clock time: background tabs throttle setInterval, which would under-count.
  const startedAt = useRef(Date.now());
  useEffect(() => {
    startedAt.current = Date.now();
  }, [total]);

  const finish = (secondsWorked: number) => {
    if (logged.current) return;
    logged.current = true;
    const m = Math.floor(secondsWorked / 60);
    if (m >= 1) onLog(m);
    onClose();
  };

  useEffect(() => {
    const id = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedAt.current) / 1000);
      setLeft(Math.max(0, total - elapsed));
    }, 1000);
    return () => clearInterval(id);
  }, [total]);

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
        <button onClick={() => finish(Math.min(total, Math.floor((Date.now() - startedAt.current) / 1000)))}>{total - left >= 60 ? "Done for now" : "Cancel"}</button>
      </div>
    </div>
  );
}
