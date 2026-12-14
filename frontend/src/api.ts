const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Step = {
  id: number;
  position: number;
  text: string;
  planned_for: string | null;
  done: boolean;
  estimate_minutes: number;
  actual_minutes: number | null;
};

export type Assignment = {
  id: number;
  title: string;
  course: string;
  notes: string;
  due_at: string | null;
  done: boolean;
  created_at: string;
  steps: Step[];
};

export type NewAssignment = { title: string; course?: string; notes?: string; due_at?: string | null };
export type Stats = {
  streak: number;
  today_minutes: number;
  total_minutes: number;
  steps_done: number;
  estimate_factor: number;
  calibration_samples: number;
};

export type Reality = {
  verdict: "ok" | "tight" | "unrealistic" | "overdue" | "no_due_date" | "done";
  remaining_minutes: number;
  adjusted_minutes: number;
  days_left: number;
  start_by: string | null;
  message: string;
};
export type RealityReport = {
  estimate_factor: number;
  calibration_samples: number;
  daily_minutes: number;
  assignments: Record<string, Reality>;
};

let token: string | null = localStorage.getItem("token");

export const hasToken = () => token !== null;

export function logout() {
  token = null;
  localStorage.removeItem("token");
}

// Minutes ahead of UTC, so the server can work out "today" in the user's time zone.
const tz = () => -new Date().getTimezoneOffset();

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = BASE + path + (path.includes("?") ? "&" : "?") + `tz_offset=${tz()}`;
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (res.status === 401 && token) logout();
  if (!res.ok) {
    const detail = await res.json().catch(() => null);
    throw new Error(typeof detail?.detail === "string" ? detail.detail : `Request failed (${res.status})`);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

export async function authenticate(mode: "login" | "register", email: string, password: string) {
  const data = await request<{ access_token: string }>(`/auth/${mode}`, send("POST", { email, password }));
  token = data.access_token;
  localStorage.setItem("token", token);
}

export const listAssignments = () => request<Assignment[]>("/assignments");
export const createAssignment = (body: NewAssignment) => request<Assignment>("/assignments", send("POST", body));
export const removeAssignment = (id: number) => request<void>(`/assignments/${id}`, send("DELETE"));
export const breakDown = (id: number, replace = false, kind = "") =>
  request<Assignment>(`/assignments/${id}/breakdown?replace=${replace}${kind ? `&kind=${kind}` : ""}`, send("POST"));
export const replan = (id: number) => request<Assignment>(`/assignments/${id}/replan`, send("POST"));
export const addStep = (id: number, text: string) => request<Assignment>(`/assignments/${id}/steps`, send("POST", { text }));
export const setStepDone = (id: number, done: boolean, actual_minutes?: number) =>
  request<Assignment>(`/steps/${id}`, send("PATCH", { done, ...(actual_minutes ? { actual_minutes } : {}) }));
export const setActual = (id: number, actual_minutes: number) =>
  request<Assignment>(`/steps/${id}`, send("PATCH", { actual_minutes }));
export const setEstimate = (id: number, estimate_minutes: number) =>
  request<Assignment>(`/steps/${id}`, send("PATCH", { estimate_minutes }));
export const removeStep = (id: number) => request<Assignment>(`/steps/${id}`, send("DELETE"));
export const logFocus = (minutes: number, assignment_id: number | null, step_id: number | null = null) =>
  request<{ ok: boolean }>("/focus-sessions", send("POST", { minutes, assignment_id, step_id }));
export const getReality = (dailyMinutes: number) => request<RealityReport>(`/reality?daily_minutes=${dailyMinutes}`);
export const getStats = () => request<Stats>("/stats");

export type StuckReason = "too_big" | "unclear" | "dreading" | "tired" | "distracted";
export const STUCK_LABELS: Record<StuckReason, string> = {
  too_big: "It's too big",
  unclear: "I'm not sure what to do",
  dreading: "I'm dreading it",
  tired: "I'm drained",
  distracted: "I keep getting pulled away",
};
export type StuckInsights = { total: number; by_reason: Record<StuckReason, number>; top_reason: StuckReason | null; tip: string };
export const reportStuck = (stepId: number, reason: StuckReason) =>
  request<{ message: string; assignment: Assignment }>(`/steps/${stepId}/stuck`, send("POST", { reason }));
export const getStuckInsights = () => request<StuckInsights>("/stuck/insights");
