"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { client } from "@/lib/api";
import { isReplayId } from "@/lib/replay";
import { useCase, useReveal } from "@/lib/useCase";
import { itemLabel } from "@/lib/steps";
import type { CaseView } from "@/lib/types";
import { periodLabel, rupees } from "@/lib/format";
import { EventLog, ModelCalls, Pipeline } from "@/components/Timeline";
import { Documents } from "@/components/Documents";
import { AnswerKeyMatch } from "@/components/AnswerKeyMatch";
import { Access } from "@/components/Access";
import { forgetKey } from "@/lib/keys";
import { Downloads, OwnerNote, PnL, ResultHero, VerifyPanel } from "@/components/Deliverables";

const STATUS: Record<string, [string, string]> = {
  running: ["Agents working", "bg-stone-100 text-stone-700"],
  new: ["Starting", "bg-stone-100 text-stone-700"],
  awaiting_review: ["Needs a person", "bg-flag-100 text-flag-700"],
  qa_failed: ["QA checks failed", "bg-flag-100 text-flag-700"],
  done: ["Closed, ready to file", "bg-ledger-100 text-ledger-700"],
  not_ready: ["Closed, not ready to file", "bg-flag-100 text-flag-700"],
};

/** "Ready to file" needs a closed month with nothing left open, warnings included, and (on the live API) the
 * independent verifier passing. A recorded replay has no server verdict, so it goes by its open items. */
function notReadyReasons(c: CaseView): string[] {
  if (c.not_ready) return c.not_ready;
  return c.review.filter((i) => i.status === "open").map((i) => `Open: ${i.question}`);
}

export default function CasePage({ params }: { params: { id: string } }) {
  const { c, error, reload } = useCase(params.id);
  const total = c?.timeline.length ?? 0;
  const { shown, revealing, skip } = useReveal(params.id, total);
  const [showCalls, setShowCalls] = useState(false);

  useEffect(() => {
    // drop ?play so a refresh does not replay the animation
    if (window.location.search.includes("play")) window.history.replaceState(null, "", window.location.pathname);
  }, []);

  if (!c) {
    return error ? (
      <div className="card max-w-xl">
        <h1 className="font-semibold">This case could not be loaded</h1>
        <p className="mt-1 text-sm text-stone-600">{error}</p>
        <p className="mt-2 text-sm text-stone-600">
          A case opens only with its private link, which carries a key. If you have that link, open it in this browser.
          Cases on the free API also live in memory and are lost when it restarts. Start a new one from the home page.
        </p>
        <Link href="/" className="btn-primary mt-4">Back to the start</Link>
      </div>
    ) : <p className="text-stone-500">Loading the case…</p>;
  }

  const running = revealing || c.status === "running" || c.status === "new";
  const events = c.timeline.slice(0, shown);
  const open = c.review.filter((i) => i.status === "open" && i.blocking);
  const openNonBlocking = c.review.filter((i) => i.status === "open" && !i.blocking);
  const resolved = c.review.filter((i) => i.status === "resolved");
  const done = !running && c.status === "done";
  const notReady = done ? notReadyReasons(c) : [];
  const status = running ? STATUS.running : done && notReady.length ? STATUS.not_ready : STATUS[c.status] ?? [c.status, "bg-stone-100"];
  const touched = c.review.filter((i) => i.status !== "withdrawn").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">{periodLabel(c.business.period)} · {c.business.business_type || "Monthly close"}</p>
          <h1 className="mt-1 font-serif text-3xl font-semibold">{c.business.name}</h1>
          <p className="num mt-1 text-sm text-stone-500">GSTIN {c.business.gstin}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isReplayId(c.case_id) && <span className="chip bg-stone-100 text-stone-600" title="Every figure comes from a recorded run of the real pipeline">Recorded run</span>}
          {c.you && <span className="chip bg-stone-100 text-stone-600">{c.you.role === "owner" ? "You own this case" : `Reviewing as ${c.you.name}`}</span>}
          <span className={`chip ${status[1]}`}>{status[0]}</span>
        </div>
      </div>

      <section className="card">
        <Pipeline c={c} events={events} running={running} />
      </section>

      {!running && open.length > 0 && (
        <section className="animate-rise rounded-xl border border-flag-200 bg-flag-50 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="font-semibold text-flag-700">Munshi needs a person for {open.length} item{open.length > 1 ? "s" : ""}</h2>
              <p className="mt-1 text-sm text-stone-700">Everything else closed on its own. These need judgment, so the agents paused rather than guess.</p>
            </div>
            <Link href={`/cases/${c.case_id}/review`} className="btn-primary">Open the reviewer console →</Link>
          </div>
          <ul className="mt-4 flex flex-wrap gap-2">
            {open.map((i) => (
              <li key={i.id} className="chip border border-flag-200 bg-white text-flag-700">
                {itemLabel(i.type)}{i.impact > 0 ? <span className="num text-stone-500">· {rupees(i.impact)}</span> : null}
              </li>
            ))}
          </ul>
        </section>
      )}

      {!running && c.status === "qa_failed" && (
        <section className="rounded-xl border border-flag-200 bg-flag-50 p-5">
          <h2 className="font-semibold text-flag-700">The QA critic stopped this case</h2>
          <p className="mt-1 text-sm">The returns were not released because an invariant failed. Nothing is filed until it passes.</p>
          <pre className="num mt-2 whitespace-pre-wrap text-xs">{JSON.stringify(c.qa?.failures, null, 2)}</pre>
        </section>
      )}

      {c.error && (
        <section className="rounded-xl border border-flag-200 bg-flag-50 p-5">
          <h2 className="font-semibold text-flag-700">The run stopped with an error</h2>
          <p className="num mt-1 whitespace-pre-wrap text-xs">{c.error}</p>
        </section>
      )}

      {done && notReady.length > 0 && (
        <section className="animate-rise rounded-xl border border-flag-200 bg-flag-50 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="font-semibold text-flag-700">Not ready to file yet</h2>
              <p className="mt-1 text-sm text-stone-700">The returns are drafted, but {notReady.length === 1 ? "one thing needs" : `${notReady.length} things need`} a look first.</p>
            </div>
            <Link href={`/cases/${c.case_id}/review`} className="btn-primary">Open the reviewer console →</Link>
          </div>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-stone-700">
            {notReady.map((r) => <li key={r}>{r}</li>)}
          </ul>
        </section>
      )}

      {done && c.summary && <div className="animate-rise"><ResultHero c={c} /></div>}
      {done && <AnswerKeyMatch c={c} />}

      <div className="grid gap-6 lg:grid-cols-[1fr_1.15fr]">
        <section className="card h-fit">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Case timeline</h2>
            {revealing && <button className="text-xs text-stone-400 hover:text-ink" onClick={skip}>Skip animation</button>}
          </div>
          <div className="mt-2"><EventLog c={c} events={events} running={running} /></div>
          <div className="mt-4 border-t border-stone-100 pt-3">
            <button className="text-xs font-medium text-stone-500 hover:text-ink" onClick={() => setShowCalls((s) => !s)}>
              {showCalls ? "Hide" : "Show"} model calls ({c.llm_calls?.length ?? 0})
            </button>
            {showCalls && <div className="mt-2"><ModelCalls calls={c.llm_calls} /></div>}
          </div>
        </section>

        <div className="space-y-6">
          <section className="grid grid-cols-3 gap-3">
            <Metric label="Documents read" value={String(c.documents)} />
            <Metric label="Bank lines matched" value={`${c.bank_matched} / ${c.bank_lines}`} />
            <Metric label="Sent to a person" value={String(touched)} hint={c.documents ? `of ${c.documents + c.bank_lines} items` : undefined} />
          </section>

          {done && (
            <section className="card animate-rise space-y-4">
              <h2 className="font-semibold">Deliverables</h2>
              <Downloads c={c} />
            </section>
          )}

          {done && (
            <section className="card animate-rise">
              <h2 className="font-semibold">Is it right? Check it yourself</h2>
              <div className="mt-3"><VerifyPanel c={c} /></div>
            </section>
          )}

          {c.you?.role === "owner" && !running && <Access c={c} onChange={reload} />}

          {done && c.you?.role === "owner" && <DeleteCase id={c.case_id} />}

          {!done && !running && open.length === 0 && openNonBlocking.length === 0 && c.status !== "qa_failed" && (
            <p className="text-sm text-stone-500">Waiting for the case to finish…</p>
          )}
        </div>
      </div>

      {done && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="card animate-rise"><p className="eyebrow mb-3">Note to the owner</p><OwnerNote c={c} /></section>
          <section className="card animate-rise"><p className="eyebrow mb-3">Profit and loss, {periodLabel(c.business.period)}</p><PnL c={c} /></section>
        </div>
      )}

      {!running && <Documents c={c} />}

      {resolved.length > 0 && !running && (
        <section className="card">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Decisions on record</h2>
            <Link href={`/cases/${c.case_id}/review`} className="text-xs text-stone-500 hover:text-ink">Open in console</Link>
          </div>
          <ul className="mt-3 divide-y divide-stone-100">
            {resolved.map((i) => (
              <li key={i.id} className="flex flex-wrap items-baseline justify-between gap-2 py-2 text-sm">
                <span className="min-w-0 flex-1 text-stone-700"><span className="chip mr-2 bg-stone-100 text-stone-600">{itemLabel(i.type)}</span>{i.question}</span>
                <span className="font-medium">{i.options.find((o) => o.key === i.answer)?.label} <span className="text-xs font-normal text-stone-400">· {i.answered_by}</span></span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function DeleteCase({ id }: { id: string }) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function remove() {
    setBusy(true); setErr(null);
    try {
      await client.remove(id);
      forgetKey(id);
      router.push("/?deleted=1");
    } catch (e) {
      setErr((e as Error).message); setBusy(false);
    }
  }

  return (
    <section className="card animate-rise">
      <h2 className="font-semibold">Done with this case?</h2>
      <p className="mt-1 text-sm text-stone-600">
        Deleting erases the uploaded files, the books and the returns from the server now, instead of waiting for it to restart.
        Download anything you want to keep first.
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {!confirming ? (
          <button type="button" className="text-sm font-medium text-flag-700 underline underline-offset-2" onClick={() => setConfirming(true)}>Delete this case</button>
        ) : (
          <>
            <button type="button" className="btn-danger" disabled={busy} onClick={remove}>{busy ? "Deleting…" : "Yes, delete everything"}</button>
            <button type="button" className="text-sm text-stone-500 hover:text-ink" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
          </>
        )}
        {err && <span className="text-sm text-flag-700">{err}</span>}
      </div>
    </section>
  );
}

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="card p-4">
      <div className="text-xs text-stone-500">{label}</div>
      <div className="num mt-1 text-xl sm:text-2xl">{value}</div>
      {hint && <div className="text-[11px] text-stone-400">{hint}</div>}
    </div>
  );
}
