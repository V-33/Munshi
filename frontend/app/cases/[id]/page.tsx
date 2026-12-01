"use client";
import { useCallback, useEffect, useState } from "react";
import { API, CaseView, ReviewItem, api, rupees } from "@/lib/api";

const STEPS = ["intake", "extract", "categorise", "reconcile", "tax", "qa", "deliver"];

export default function CasePage({ params }: { params: { id: string } }) {
  const [c, setC] = useState<CaseView | null>(null);
  const [verify, setVerify] = useState<null | { verified: boolean; checks: { check: string; passed: boolean }[] }>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api<CaseView>(`/cases/${params.id}`).then(setC).catch((e) => setError(String(e))), [params.id]);
  useEffect(() => { load(); }, [load]);

  async function answer(item: ReviewItem, key: string) {
    let payload: unknown = undefined;
    if (item.type === "unreadable_document" && key === "manual") {
      const raw = window.prompt("Paste the invoice fields as JSON (number, date, seller_name, seller_gstin, lines...)");
      if (!raw) return;
      try { payload = JSON.parse(raw); } catch { setError("That was not valid JSON."); return; }
    }
    try {
      setC(await api<CaseView>(`/cases/${params.id}/review/${encodeURIComponent(item.id)}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answer: key, payload }),
      }));
    } catch (e) { setError(String(e)); }
  }

  if (!c) return <p className="text-stone-500">{error ?? "Loading..."}</p>;
  const done = new Set(c.timeline.map((t) => t.state));
  const open = c.review.filter((i) => i.status === "open");
  const resolved = c.review.filter((i) => i.status === "resolved");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{c.business.name}</h1>
        <p className="num text-sm text-stone-500">{c.business.gstin} · {c.business.period} · status: {c.status.replace("_", " ")}</p>
      </div>

      <ol className="flex flex-wrap gap-2">
        {STEPS.map((s) => (
          <li key={s} className={`rounded-full px-3 py-1 text-xs ${done.has(s) ? "bg-ledger-100 text-ledger-700" : "bg-stone-100 text-stone-500"}`}>{s}</li>
        ))}
      </ol>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="card"><div className="text-xs text-stone-500">Documents read</div><div className="num text-2xl">{c.documents}</div></div>
        <div className="card"><div className="text-xs text-stone-500">Bank lines matched</div><div className="num text-2xl">{c.bank_matched} / {c.bank_lines}</div></div>
        <div className="card"><div className="text-xs text-stone-500">GST payable</div>
          <div className="num text-2xl">{c.summary ? rupees(c.summary.cash_payable_total) : "pending review"}</div></div>
      </div>

      {open.length > 0 && (
        <section className="card border-flag-500/30">
          <h2 className="font-semibold">Needs your decision ({open.length})</h2>
          <ul className="mt-3 space-y-4">
            {open.map((i) => (
              <li key={i.id} className="rounded-lg bg-flag-50 p-4">
                <p className="text-sm">{i.question}</p>
                {i.impact > 0 && <p className="num mt-1 text-xs text-stone-500">At stake: {rupees(i.impact)}</p>}
                <div className="mt-3 flex flex-wrap gap-2">
                  {i.options.map((o) => (
                    <button key={o.key} onClick={() => answer(i, o.key)}
                      className={o.key === i.suggested ? "btn-primary" : "btn-ghost"}>{o.label}</button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {c.status === "done" && (
        <section className="card space-y-3">
          <h2 className="font-semibold">Your deliverables</h2>
          <div className="flex flex-wrap gap-2">
            {Object.values(c.outputs).map((f) => (
              <a key={f} className="btn-ghost" href={`${API}/cases/${c.case_id}/files/${f}`} target="_blank">{f}</a>
            ))}
          </div>
          <button className="btn-primary" onClick={async () => setVerify(await api(`/cases/${c.case_id}/verify`))}>Verify these returns independently</button>
          {verify && (
            <ul className="space-y-1 text-sm">
              {verify.checks.map((ch) => (
                <li key={ch.check} className={ch.passed ? "text-ledger-700" : "text-flag-500"}>{ch.passed ? "PASS" : "FAIL"} · {ch.check}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      {resolved.length > 0 && (
        <section className="card">
          <h2 className="font-semibold">Decisions on record</h2>
          <ul className="mt-2 space-y-1 text-sm text-stone-600">
            {resolved.map((i) => <li key={i.id}>{i.question} <b>{i.options.find((o) => o.key === i.answer)?.label}</b></li>)}
          </ul>
        </section>
      )}

      <section className="card">
        <h2 className="font-semibold">Timeline</h2>
        <ul className="mt-2 space-y-1 text-sm text-stone-600">
          {c.timeline.map((t, n) => <li key={n}><span className="num text-stone-400">{new Date(t.at * 1000).toLocaleTimeString()}</span> {t.state}{t.note ? `: ${t.note}` : ""}</li>)}
        </ul>
      </section>
      {error && <p className="text-sm text-flag-500">{error}</p>}
    </div>
  );
}
