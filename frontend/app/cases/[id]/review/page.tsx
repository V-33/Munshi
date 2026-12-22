"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { client } from "@/lib/api";
import { isReplayId, replay } from "@/lib/replay";
import { useCase } from "@/lib/useCase";
import { isFileRef, itemLabel } from "@/lib/steps";
import { fileName, rupees } from "@/lib/format";
import type { ManualDoc, ReviewItem } from "@/lib/types";
import { BankLine, DocViewer } from "@/components/DocViewer";
import { InvoiceForm } from "@/components/InvoiceForm";
import { Stamp, StampInfo } from "@/components/Stamp";

export default function ReviewConsole({ params }: { params: { id: string } }) {
  const router = useRouter();
  const { c, setC, error, setError } = useCase(params.id);
  const [sel, setSel] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [docIdx, setDocIdx] = useState(0);
  const [stamp, setStamp] = useState<StampInfo | null>(null);

  const items = useMemo(() => (c?.review ?? []).filter((i) => i.status !== "withdrawn"), [c]);
  const open = items.filter((i) => i.status === "open");
  const blockingOpen = open.filter((i) => i.blocking);
  const item = items.find((i) => i.id === sel) ?? open[0] ?? items[0];

  useEffect(() => { setDocIdx(0); }, [item?.id]);

  if (!c) return <p className="text-stone-500">{error ?? "Loading the review queue…"}</p>;

  const replayCase = isReplayId(c.case_id);
  const decided = items.length - open.length;
  const allDone = blockingOpen.length === 0 && c.status !== "running";

  async function answer(it: ReviewItem, key: string, payload?: ManualDoc) {
    setBusy(true); setError(null); setNotice(null);
    try {
      const v = await client.answer(c!.case_id, it.id, key, payload);
      const reject = key === "discard" || key === "hold";
      const label = key === "manual" ? "Keyed in" : reject ? "Rejected" : key === it.suggested ? "Approved" : "Overridden";
      setStamp({ text: label, sub: `by ${c!.you?.name ?? "reviewer"} · ${new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}`, tone: reject ? "no" : "ok", n: Date.now() });
      if (v.notice) setNotice(v.notice);
      // let the stamp land on this document before the console moves to the next one
      await new Promise((r) => setTimeout(r, 900));
      setC(v);
      const next = v.review.find((i) => i.status === "open" && i.id !== it.id);
      setSel(next?.id ?? null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const fileRefs = item ? item.refs.filter(isFileRef) : [];
  const bankRefs = item ? item.refs.filter((r) => !isFileRef(r)) : [];
  const bankFile = c.files?.find((f) => /bank/i.test(f) && f.endsWith(".csv")) ?? "bank_statement.csv";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href={`/cases/${c.case_id}`} className="text-xs text-stone-500 hover:text-ink">← {c.business.name}</Link>
          <h1 className="font-serif text-2xl font-semibold">Reviewer console</h1>
        </div>
        <div className="flex items-center gap-3">
          <div className="w-40">
            <div className="flex justify-between text-xs text-stone-500"><span>Decided</span><span className="num">{decided} / {items.length}</span></div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-stone-200">
              <div className="h-full rounded-full bg-ledger-500 transition-all duration-500" style={{ width: `${items.length ? (decided / items.length) * 100 : 0}%` }} />
            </div>
          </div>
        </div>
      </div>

      {allDone && (
        <div className="animate-rise flex flex-wrap items-center justify-between gap-3 rounded-xl border border-ledger-200 bg-ledger-50 p-4">
          <p className="text-sm text-ledger-900">
            <strong>Every flagged item is decided.</strong>{" "}
            {c.status === "done" ? "The agents finished the month with your answers." : "The agents are picking the case back up."}
          </p>
          <button className="btn-primary" onClick={() => router.push(`/cases/${c.case_id}`)}>Back to the case →</button>
        </div>
      )}
      {notice && <p className="rounded-lg bg-saffron-50 px-4 py-2 text-sm text-stone-700">{notice}</p>}
      {error && <p className="rounded-lg bg-flag-50 px-4 py-2 text-sm text-flag-700">{error}</p>}

      <div className="grid gap-4 lg:grid-cols-[180px_minmax(0,1fr)_minmax(0,1fr)] xl:grid-cols-[200px_minmax(0,1.05fr)_minmax(0,1fr)]">
        {/* queue */}
        <nav aria-label="Review queue" className="space-y-1 lg:sticky lg:top-20 lg:h-fit">
          {items.map((i) => {
            const active = item?.id === i.id;
            return (
              <button key={i.id} onClick={() => { setSel(i.id); setNotice(null); }}
                className={`w-full rounded-lg border px-3 py-2 text-left transition ${active ? "border-ink bg-white shadow-sm" : "border-transparent hover:bg-white"}`}>
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-xs font-semibold ${i.status === "open" ? "text-flag-700" : "text-ledger-700"}`}>
                    {i.status === "open" ? "●" : "✓"} {itemLabel(i.type)}
                  </span>
                  {!i.blocking && <span className="text-[10px] text-stone-400">FYI</span>}
                </div>
                <div className="num mt-0.5 truncate text-[11px] text-stone-500">{fileName(i.refs[0] ?? i.id)}</div>
                {i.impact > 0 && <div className="num text-[11px] text-stone-400">{rupees(i.impact)} at stake</div>}
              </button>
            );
          })}
          {items.length === 0 && <p className="text-sm text-stone-500">Nothing needs a person on this case.</p>}
        </nav>

        {/* evidence */}
        <div className="relative min-w-0 space-y-3 lg:sticky lg:top-20 lg:h-fit">
          <Stamp s={stamp} />
          {item && fileRefs.length > 1 && (
            <div className="flex gap-1">
              {fileRefs.map((r, n) => (
                <button key={r} onClick={() => setDocIdx(n)} className={`btn-sm rounded-md ${docIdx === n ? "btn-primary" : "btn-ghost"}`}>{fileName(r)}</button>
              ))}
            </div>
          )}
          {item && fileRefs.length > 0 && (
            <DocViewer url={client.inputUrl(c.case_id, fileRefs[Math.min(docIdx, fileRefs.length - 1)])} path={fileRefs[Math.min(docIdx, fileRefs.length - 1)]} />
          )}
          {item && bankRefs.map((r) => <BankLine key={r} url={client.inputUrl(c.case_id, bankFile)} refNo={r} />)}
          {item && fileRefs.length === 0 && bankRefs.length === 0 && (
            <div className="card text-sm text-stone-500">No document is attached to this item.</div>
          )}
        </div>

        {/* decision */}
        {item && (
          <section key={item.id} className="card animate-rise h-fit space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`chip ${item.status === "open" ? "bg-flag-100 text-flag-700" : "bg-ledger-100 text-ledger-700"}`}>{itemLabel(item.type)}</span>
              {item.impact > 0 && <span className="chip bg-stone-100 text-stone-700"><span className="num">{rupees(item.impact)}</span> at stake</span>}
              {item.confidence > 0 && <span className="chip bg-stone-100 text-stone-500">Munshi {Math.round(item.confidence * 100)}% sure</span>}
              {!item.blocking && <span className="chip bg-stone-100 text-stone-500">Does not block the return</span>}
            </div>
            <p className="text-[15px] leading-relaxed">{item.question}</p>

            {item.status === "resolved" ? (
              <div className="rounded-lg bg-ledger-50 p-3 text-sm">
                Decided: <strong>{item.options.find((o) => o.key === item.answer)?.label}</strong>
                <span className="text-stone-500"> by {item.answered_by}</span>
                {item.answer === "manual" && item.payload && <KeyedSummary p={item.payload as unknown as ManualDoc} />}
              </div>
            ) : item.type === "unreadable_document" ? (
              <InvoiceForm
                business={c.business}
                busy={busy}
                onApprove={(doc) => answer(item, "manual", doc)}
                onReject={() => answer(item, "discard")}
                prefill={replayCase ? async () => ((await replay.recordedAnswer(c.case_id, item.id))?.payload as ManualDoc) ?? null : undefined}
              />
            ) : (
              <Choices item={item} busy={busy} onPick={(k) => answer(item, k)} />
            )}
          </section>
        )}
      </div>
    </div>
  );
}

/** Approve takes Munshi's suggestion; every other option is an explicit override. */
function Choices({ item, busy, onPick }: { item: ReviewItem; busy: boolean; onPick: (k: string) => void }) {
  const suggested = item.options.find((o) => o.key === item.suggested) ?? item.options[0];
  const others = item.options.filter((o) => o.key !== suggested.key);
  return (
    <div className="space-y-3">
      <div className="rounded-lg border border-ledger-200 bg-ledger-50 p-3">
        <p className="eyebrow text-ledger-700">Munshi suggests</p>
        <p className="mt-1 text-sm font-medium">{suggested.label}</p>
        <button className="btn-primary mt-3 w-full" disabled={busy} onClick={() => onPick(suggested.key)}>{busy ? "Saving…" : "Approve"}</button>
      </div>
      {others.length > 0 && (
        <div>
          <p className="eyebrow mb-2">Or override</p>
          <div className="flex flex-col gap-2">
            {others.map((o) => (
              <button key={o.key} className={o.key === "discard" || o.key === "hold" ? "btn-danger justify-start" : "btn-ghost justify-start"} disabled={busy} onClick={() => onPick(o.key)}>
                {o.key === "discard" ? "Reject: " : ""}{o.label}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function KeyedSummary({ p }: { p: ManualDoc }) {
  if (!p?.lines) return null;
  return (
    <div className="mt-2 space-y-1 text-xs text-stone-600">
      <div className="num">{p.number} · {p.date} · {p.seller_name} {p.seller_gstin ? `(${p.seller_gstin})` : ""}</div>
      {p.lines.map((l, i) => <div key={i} className="num">HSN {l.hsn} · {l.description} · {rupees(Number(l.taxable_value))}</div>)}
    </div>
  );
}
