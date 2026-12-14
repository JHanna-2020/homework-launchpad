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

  // Show the countdown in the browser tab, so you can see it while working in another tab or window.
  useEffect(() => {
    const original = document.title;
    return () => {
      document.title = original;
    };
  }, []);
  useEffect(() => {
    document.title = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")} focus · Homework Launchpad`;
  }, [left]);

  // Keep a phone's screen awake while the timer runs (not available everywhere; fine if missing).
  useEffect(() => {
    let lock: { release: () => Promise<void> } | null = null;
    const nav = navigator as Navigator & { wakeLock?: { request: (t: "screen") => Promise<{ release: () => Promise<void> }> } };
    nav.wakeLock?.request("screen").then((l) => (lock = l)).catch(() => {});
    return () => {
      lock?.release().catch(() => {});
    };
  }, []);

  // Escape stops the timer and still logs the time you worked; focus starts on the button.
  const stop = () => finish(Math.min(total, Math.floor((Date.now() - startedAt.current) / 1000)));
  const stopRef = useRef(stop);
  stopRef.current = stop;
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    button.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && stopRef.current();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  const pct = ((total - left) / total) * 100;

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Focus timer">
      <div className="timer">
        <p className="muted">Just {minutes} minutes. You can stop after.</p>
        <h2>{label}</h2>
        <div className="clock" role="timer" aria-label={`${Number(mm)} minutes ${Number(ss)} seconds left`}>
          {mm}:{ss}
        </div>
        <div className="bar">
          <span style={{ width: `${pct}%` }} />
        </div>
        <button ref={button} onClick={stop}>{total - left >= 60 ? "Done for now" : "Cancel"}</button>
      </div>
    </div>
  );
}
