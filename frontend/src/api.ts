const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Assignment = {
  id: number;
  title: string;
  course: string;
  notes: string;
  due_at: string | null;
  done: boolean;
  created_at: string;
};

export type NewAssignment = { title: string; course?: string; notes?: string; due_at?: string | null };

let token: string | null = localStorage.getItem("token");

export const hasToken = () => token !== null;

export function logout() {
  token = null;
  localStorage.removeItem("token");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(BASE + path, {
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

export async function authenticate(mode: "login" | "register", email: string, password: string) {
  const data = await request<{ access_token: string }>(`/auth/${mode}`, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  token = data.access_token;
  localStorage.setItem("token", token);
}

export const listAssignments = () => request<Assignment[]>("/assignments");
export const createAssignment = (body: NewAssignment) =>
  request<Assignment>("/assignments", { method: "POST", body: JSON.stringify(body) });
export const setDone = (id: number, done: boolean) =>
  request<Assignment>(`/assignments/${id}`, { method: "PATCH", body: JSON.stringify({ done }) });
export const removeAssignment = (id: number) => request<void>(`/assignments/${id}`, { method: "DELETE" });
