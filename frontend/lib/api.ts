import type { CaseView, VerifyResult } from "./types";
import { replay, isReplayId } from "./replay";
import { getKey, setKey } from "./keys";

export * from "./types";
export { rupees, rupeesShort } from "./format";

/** Where the FastAPI backend lives. Unset in a deployed build means the app runs on recorded cases only. */
export const API = process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");
/** NEXT_PUBLIC_MODE=replay forces recorded cases even when an API is configured (safe mode for a demo). */
export const FORCE_REPLAY = process.env.NEXT_PUBLIC_MODE === "replay";

export const REPLAYS = [
  { name: "sample-month", label: "Hayer Electronics", blurb: "Electronics shop, Gujarat. 47 documents, a photo the model could not read, a WhatsApp duplicate and a bank payment with no bill." },
  { name: "it-services", label: "Small IT services firm", blurb: "Three-person services firm. Photographed bills, a supplier missing from GSTR-2B and an unexplained payment." },
];

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API) throw new Error("No API is configured for this deployment.");
  const r = await fetch(`${API}${path}`, { cache: "no-store", ...init });
  if (!r.ok) {
    const text = await r.text();
    let msg = text || r.statusText;
    try { msg = JSON.parse(text).detail ?? msg; } catch { /* plain text */ }
    if (r.status === 409) msg = "The agents are still working on this case. Try again in a moment.";
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return r.json();
}

export type ApiHealth = "live" | "waking" | "offline";

/** Ping the API. A free Render instance can take ~50 s to wake, so a slow answer is "waking", not "offline". */
export async function checkHealth(timeoutMs = 4000): Promise<ApiHealth> {
  if (!API || FORCE_REPLAY) return "offline";
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetch(`${API}/health`, { signal: ctrl.signal, cache: "no-store" });
    return r.ok ? "live" : "offline";
  } catch (e) {
    return (e as Error).name === "AbortError" ? "waking" : "offline";
  } finally {
    clearTimeout(t);
  }
}

/** The case's access key as a header (see lib/keys.ts). */
const keyed = (id: string, headers: Record<string, string> = {}): Record<string, string> => {
  const k = getKey(id);
  return k ? { ...headers, "X-Munshi-Key": k } : headers;
};
const keyQuery = (id: string) => {
  const k = getKey(id);
  return k ? `?key=${encodeURIComponent(k)}` : "";
};
/** A new case comes back with its owner key, once: keep it in this browser. */
const keep = (v: CaseView) => { if (v.key) setKey(v.case_id, v.key); return v; };

/** One client for both the live API and recorded replays; replay case ids start with "replay-". */
export const client = {
  async sample(archetype: string, seed = Math.floor(Math.random() * 100000), hard = false): Promise<CaseView> {
    return keep(await api<CaseView>(`/cases/sample?archetype=${archetype}&seed=${seed}&background=1${hard ? "&hard=1" : ""}`, { method: "POST" }));
  },
  async upload(form: FormData): Promise<CaseView> {
    return keep(await api<CaseView>(`/cases?background=1`, { method: "POST", body: form }));
  },
  async get(id: string): Promise<CaseView> {
    return isReplayId(id) ? replay.get(id) : api<CaseView>(`/cases/${id}`, { headers: keyed(id) });
  },
  /** Owner only: a key for a named reviewer. Their decisions are recorded under that name. */
  async invite(id: string, name: string): Promise<{ name: string; key: string }> {
    return api(`/cases/${id}/reviewers`, { method: "POST", headers: keyed(id, { "Content-Type": "application/json" }), body: JSON.stringify({ name }) });
  },
  async uninvite(id: string, name: string): Promise<{ removed: boolean }> {
    return api(`/cases/${id}/reviewers/${encodeURIComponent(name)}`, { method: "DELETE", headers: keyed(id) });
  },
  async answer(id: string, itemId: string, answer: string, payload?: unknown): Promise<CaseView> {
    if (isReplayId(id)) return replay.answer(id, itemId, answer, payload);
    return api<CaseView>(`/cases/${id}/review/${encodeURIComponent(itemId)}?background=1`, {
      method: "POST",
      headers: keyed(id, { "Content-Type": "application/json" }),
      body: JSON.stringify({ answer, payload }),
    });
  },
  /** Erase a live case and its files from the server. Recorded replays have nothing on the server. */
  async remove(id: string): Promise<{ deleted: boolean }> {
    if (isReplayId(id)) return { deleted: false };
    return api<{ deleted: boolean }>(`/cases/${id}`, { method: "DELETE", headers: keyed(id) });
  },
  async verify(id: string): Promise<VerifyResult> {
    return isReplayId(id) ? replay.verify(id) : api<VerifyResult>(`/cases/${id}/verify`, { headers: keyed(id) });
  },
  inputUrl(id: string, path: string): string {
    return isReplayId(id) ? replay.inputUrl(id, path) : `${API}/cases/${id}/inputs/${path.split("/").map(encodeURIComponent).join("/")}${keyQuery(id)}`;
  },
  fileUrl(id: string, name: string): string {
    return isReplayId(id) ? replay.fileUrl(id, name) : `${API}/cases/${id}/files/${encodeURIComponent(name)}${keyQuery(id)}`;
  },
};
