"use client";
import { useEffect, useState } from "react";
import { API, ApiHealth, FORCE_REPLAY, checkHealth } from "@/lib/api";

let shared: Promise<ApiHealth> | null = null;
/** One health check per page load, shared by every component that asks. */
export function useApiHealth() {
  const [h, setH] = useState<ApiHealth | "checking">(API && !FORCE_REPLAY ? "checking" : "offline");
  useEffect(() => {
    if (!API || FORCE_REPLAY) return;
    shared ??= checkHealth();
    shared.then((r) => {
      setH(r);
      if (r === "waking") {
        // a free instance wakes in under a minute; check again with a long timeout and update the badge
        checkHealth(60000).then((r2) => { shared = Promise.resolve(r2); setH(r2); });
      }
    });
  }, []);
  return h;
}

export function ModeBadge() {
  const h = useApiHealth();
  const style = {
    live: ["bg-ledger-100 text-ledger-700", "bg-ledger-500", "Live API"],
    checking: ["bg-stone-100 text-stone-600", "bg-stone-400 animate-pulse", "Connecting"],
    waking: ["bg-saffron-100 text-saffron-500", "bg-saffron-500 animate-pulse", "API waking up"],
    offline: ["bg-stone-100 text-stone-600", "bg-stone-400", "Recorded runs"],
  }[h];
  return (
    <span className={`chip ${style[0]}`} title={h === "offline" ? "No API connected: cases replay a recorded pipeline run" : API}>
      <span className={`h-1.5 w-1.5 rounded-full ${style[1]}`} />
      {style[2]}
    </span>
  );
}
