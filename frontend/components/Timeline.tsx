"use client";
import type { CaseView, LlmCall, TimelineEvent } from "@/lib/types";
import { STEPS, StepState, stepOf, stepStates } from "@/lib/steps";

const dot: Record<StepState, string> = {
  done: "bg-ledger-700 text-white border-ledger-700",
  active: "bg-white text-ledger-700 border-ledger-500 animate-pulseRing",
  waiting: "bg-flag-500 text-white border-flag-500",
  failed: "bg-flag-700 text-white border-flag-700",
  todo: "bg-white text-stone-400 border-stone-300",
};

function Glyph({ st, n }: { st: StepState; n: number }) {
  if (st === "done") return <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" aria-hidden><path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>;
  if (st === "waiting") return <span className="text-xs font-bold">!</span>;
  if (st === "failed") return <span className="text-xs font-bold">×</span>;
  return <span className="text-[11px] font-semibold">{n}</span>;
}

/** The eight steps of a case as a stepper: which agent has finished, which is working, where a person is needed. */
export function Pipeline({ c, events, running }: { c: CaseView; events: TimelineEvent[]; running: boolean }) {
  const states = stepStates(c, events, running);
  return (
    <ol className="grid grid-cols-4 gap-y-5 sm:grid-cols-8">
      {STEPS.map((s, i) => {
        const st = states[s.key];
        return (
          <li key={s.key} className="relative flex flex-col items-center text-center" title={s.does}>
            {i > 0 && (
              <span className={`absolute right-1/2 top-[13px] hidden h-0.5 w-full sm:block ${st === "todo" || st === "active" ? "bg-stone-200" : "bg-ledger-500"}`} aria-hidden />
            )}
            <span className={`relative z-10 flex h-7 w-7 items-center justify-center rounded-full border-2 transition-colors duration-300 ${dot[st]}`}>
              <Glyph st={st} n={i + 1} />
            </span>
            <span className={`mt-2 text-xs font-medium ${st === "todo" ? "text-stone-400" : st === "waiting" ? "text-flag-700" : "text-ink"}`}>
              <span className="sm:hidden">{s.short ?? s.agent}</span><span className="hidden sm:inline">{s.agent}</span>
            </span>
            <span className="text-[11px] text-stone-400">
              {st === "active" ? "working…" : st === "waiting" ? "your turn" : st === "done" ? "done" : st === "failed" ? "failed" : ""}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

type Row = { kind: "event"; e: TimelineEvent; t: number } | { kind: "review"; n: number };

/** The case log, one line per agent step, with a marker where a reviewer answered and the case resumed. */
export function EventLog({ c, events, running }: { c: CaseView; events: TimelineEvent[]; running: boolean }) {
  const t0 = events[0]?.at ?? 0;
  const rows: Row[] = [];
  const resolved = c.review.filter((i) => i.status === "resolved").length;
  events.forEach((e, idx) => {
    // categorise after reconcile means the pipeline resumed after a round of review
    if (idx > 0 && e.state === "categorise" && events[idx - 1].state === "reconcile") rows.push({ kind: "review", n: resolved });
    rows.push({ kind: "event", e, t: e.at - t0 });
  });
  const last = events[events.length - 1];
  const awaiting = !running && c.status === "awaiting_review";

  return (
    <ul className="space-y-0">
      {rows.map((r, i) =>
        r.kind === "review" ? (
          <li key={`r${i}`} className="animate-rise flex gap-3 py-2">
            <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-flag-500" />
            <p className="text-sm text-flag-700">A reviewer answered the flagged items; the agents picked the case back up.</p>
          </li>
        ) : (
          <li key={`e${i}`} className="animate-rise flex gap-3 py-2">
            <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-ledger-500" />
            <div className="min-w-0 flex-1">
              <p className="text-sm">
                <span className="font-medium">{stepOf(r.e.state)?.agent ?? r.e.state}</span>
                {r.e.note ? <span className="text-stone-600">: {r.e.note}</span> : <span className="text-stone-400">: done</span>}
              </p>
              <p className="text-xs text-stone-400">{stepOf(r.e.state)?.does}</p>
            </div>
            <span className="num shrink-0 text-xs text-stone-400">+{r.t.toFixed(2)}s</span>
          </li>
        ),
      )}
      {running && (
        <li className="flex gap-3 py-2 text-sm text-stone-500">
          <span className="mt-1.5 h-2 w-2 shrink-0 animate-pulse rounded-full bg-stone-400" />
          {last ? "Next agent working…" : "Starting the case…"}
        </li>
      )}
      {awaiting && (
        <li className="flex gap-3 py-2 text-sm font-medium text-flag-700">
          <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-flag-500" />
          Paused for a person: {c.review.filter((i) => i.status === "open" && i.blocking).length} item(s) need a decision.
        </li>
      )}
    </ul>
  );
}

const TASK_LABEL: Record<string, string> = {
  extract_invoice: "Read an invoice",
  categorise: "Categorise",
  categorise_bank: "Categorise bank lines",
  match_names: "Match party names",
  owner_note: "Word the owner note",
};

/** Which model served each call, including fallbacks and calls that failed and were sent to a person. */
export function ModelCalls({ calls }: { calls: LlmCall[] }) {
  if (!calls?.length) return <p className="text-sm text-stone-500">No model calls: every document was read from its text layer.</p>;
  const groups = new Map<string, { task: string; who: string; ok: number; fail: number; cached: number; ms: number }>();
  for (const k of calls) {
    const who = k.provider === "none" ? "no model available" : `${k.provider} · ${k.model}`;
    const key = `${k.task}|${who}`;
    const g = groups.get(key) ?? { task: k.task, who, ok: 0, fail: 0, cached: 0, ms: 0 };
    if (k.ok) g.ok += 1; else g.fail += 1;
    if (k.cached) g.cached += 1;
    g.ms += k.latency_ms ?? 0;
    groups.set(key, g);
  }
  const offline = calls.every((k) => k.provider === "none" || k.cached);
  return (
    <div className="space-y-2">
      <table className="w-full text-sm">
        <thead><tr className="text-left text-xs text-stone-500"><th className="py-1 font-medium">Task</th><th className="font-medium">Served by</th><th className="text-right font-medium">OK</th><th className="text-right font-medium">Failed</th></tr></thead>
        <tbody>
          {[...groups.values()].map((g) => (
            <tr key={g.task + g.who} className="border-t border-stone-100">
              <td className="py-1.5">{TASK_LABEL[g.task] ?? g.task.replace(/_/g, " ")}</td>
              <td className="text-stone-600">{g.who}{g.cached ? <span className="text-stone-400"> ({g.cached} replayed)</span> : null}</td>
              <td className="num text-right">{g.ok}</td>
              <td className={`num text-right ${g.fail ? "text-flag-700" : ""}`}>{g.fail}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {offline && (
        <p className="text-xs text-stone-500">
          This case ran without model keys. Photos no model could read went to the reviewer instead of being guessed.
        </p>
      )}
    </div>
  );
}
