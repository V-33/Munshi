"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { client } from "./api";
import { captureKeyFromUrl } from "./keys";
import type { CaseView } from "./types";

/** Loads a case and keeps polling while the backend is still running it (background mode). */
export function useCase(id: string) {
  const [c, setC] = useState<(CaseView & { notice?: string }) | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>();

  const load = useCallback(async () => {
    captureKeyFromUrl(id); // a shared link carries its key once; after that it lives in this browser
    try {
      const v = await client.get(id);
      setC(v);
      setError(null);
      return v;
    } catch (e) {
      setError((e as Error).message);
      return null;
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    clearTimeout(timer.current);
    if (c && (c.status === "running" || c.status === "new")) timer.current = setTimeout(load, 700);
    return () => clearTimeout(timer.current);
  }, [c, load]);

  return { c, setC, error, setError, reload: load };
}

/**
 * Shows timeline events one at a time, so a case that ran in a second still reads as a sequence of agent steps
 * on screen. Real timestamps are kept; only the pace of showing them changes. The count shown survives a trip
 * to the reviewer console, so the steps that run after review animate in when the person comes back.
 */
export function useReveal(id: string, total: number, stepMs = 650) {
  const key = `munshi:shown:${id}`;
  const [shown, setShown] = useState<number | null>(null);

  useEffect(() => {
    let start: number | null = null;
    try { const s = sessionStorage.getItem(key); if (s !== null) start = Number(s); } catch { /* ignore */ }
    // ?play=1 is set when the case was just started from the home page
    const play = new URLSearchParams(window.location.search).has("play");
    setShown(start ?? (play ? 0 : Number.MAX_SAFE_INTEGER));
  }, [key]);

  useEffect(() => {
    if (shown === null) return;
    if (shown > total && total > 0) { setShown(total); return; } // so later events (after review) still animate
    if (shown >= total) return;
    const t = setTimeout(() => setShown((n) => Math.min(total, (n ?? 0) + 1)), stepMs);
    return () => clearTimeout(t);
  }, [shown, total, stepMs]);

  useEffect(() => {
    if (shown === null || total === 0) return;
    try { sessionStorage.setItem(key, String(Math.min(shown, total))); } catch { /* ignore */ }
  }, [key, shown, total]);

  const n = shown === null ? 0 : Math.min(shown, total);
  return { shown: n, revealing: shown !== null && n < total, skip: () => setShown(total) };
}
