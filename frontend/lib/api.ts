/*
 * api.ts — every call to the DHAAGA API goes through here.
 * The JWT from /auth/login is kept in sessionStorage (this browser tab only) and sent as
 * "Authorization: Bearer <token>". A 401 clears it and sends the person back to sign in.
 */
import type { User } from "./types";

export const API = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const KEY = "dhaaga.session";

export interface Session { token: string; user: User; expires_at: number }

export function getSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) || "null") as Session | null;
    if (!s || Date.now() > s.expires_at) { sessionStorage.removeItem(KEY); return null; }
    return s;
  } catch { return null; }
}

export function setSession(s: Session | null) {
  if (s) sessionStorage.setItem(KEY, JSON.stringify(s)); else sessionStorage.removeItem(KEY);
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; auth?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const s = getSession();
  if (opts.auth !== false && s) headers["Authorization"] = `Bearer ${s.token}`;
  let res: Response;
  try {
    res = await fetch(API + path, { method: opts.method || "GET", headers,
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body) });
  } catch {
    throw new ApiError(0, "Can't reach the DHAAGA server. Check that it is running.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = typeof data?.detail === "string" ? data.detail : `Request failed (${res.status})`;
    if (res.status === 401 && opts.auth !== false) {
      setSession(null);
      if (typeof window !== "undefined" && !location.pathname.startsWith("/login")) location.href = "/login";
    }
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

/* Tell the shell (KPI strip, ledger) that something changed. */
export function announceChange() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event("dhaaga:changed"));
}

export const inr = (n: number | undefined | null) =>
  n === undefined || n === null ? "-" : "₹" + Math.round(n).toLocaleString("en-IN");

export const ddmmyyyy = (iso: string | null | undefined) =>
  iso && /^\d{4}-\d{2}-\d{2}/.test(iso) ? `${iso.slice(8, 10)}-${iso.slice(5, 7)}-${iso.slice(0, 4)}` : iso || "-";

export const when = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
