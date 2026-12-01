"use client";
import { Fragment, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { client } from "@/lib/api";
import { periodLabel, rupees } from "@/lib/format";
import type { CaseView, VerifyResult } from "@/lib/types";

const FILES: { key: string; title: string; what: string }[] = [
  { key: "gstr1", title: "GSTR-1", what: "Outward supplies, in the GSTN JSON format" },
  { key: "gstr3b", title: "GSTR-3B", what: "Summary return and tax payable, GSTN JSON" },
  { key: "ledger_csv", title: "Ledger", what: "Every document, account and source file (CSV)" },
  { key: "pnl", title: "Profit & loss", what: "The month's P&L on taxable values (CSV)" },
  { key: "owner_note", title: "Note to the owner", what: "What you owe and why, in plain words" },
  { key: "bank", title: "Bank reconciliation", what: "Each bank line and what it matched (CSV)" },
  { key: "review_log", title: "Review log", what: "Every flagged item and who decided it (JSON)" },
  { key: "ledger", title: "Ledger (JSON)", what: "Machine-readable month, input to the verifier" },
  { key: "summary", title: "Tax summary", what: "Cash payable, credit used and carried (JSON)" },
  { key: "qa", title: "QA report", what: "Every check the critic ran and its result (JSON)" },
];

/** The headline: what the owner pays this month, split by head, with the credit used and carried. */
export function ResultHero({ c }: { c: CaseView }) {
  const s = c.summary!;
  const g = c.gstr3b;
  const heads: [string, keyof typeof s.cash_payable][] = [["IGST", "igst"], ["CGST", "cgst"], ["SGST", "sgst"]];
  const itc = g ? g.itc_elg.itc_net.iamt + g.itc_elg.itc_net.camt + g.itc_elg.itc_net.samt : null;
  const carried = s.credit_carried_forward.igst + s.credit_carried_forward.cgst + s.credit_carried_forward.sgst;
  const root = useRef<HTMLElement>(null);
  useGSAP(() => {
    const el = root.current?.querySelector(".payable");
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const o = { v: 0 };
    gsap.to(o, { v: s.cash_payable_total, duration: 1.6, ease: "power3.out", onUpdate: () => { el.textContent = rupees(o.v); } });
    gsap.fromTo(root.current!.querySelectorAll(".head, dl > div"), { autoAlpha: 0, y: 10 }, { autoAlpha: 1, y: 0, stagger: 0.07, delay: 0.5, duration: 0.5, ease: "power3.out" });
  }, { scope: root });
  return (
    <section ref={root} className="card overflow-hidden p-0">
      <div className="bg-ledger-900 px-6 py-6 text-white">
        <p className="text-sm text-ledger-200">GST to pay in cash for {periodLabel(c.business.period)}</p>
        <p className="payable num mt-1 text-4xl font-semibold tracking-tight sm:text-5xl">{rupees(s.cash_payable_total)}</p>
        <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-ledger-100">
          {heads.map(([l, k]) => <span key={k} className="head">{l} <span className="num">{rupees(s.cash_payable[k])}</span></span>)}
        </div>
      </div>
      <dl className="grid grid-cols-2 divide-x divide-stone-100 sm:grid-cols-4">
        <Stat label="Outward taxable value" value={g ? rupees(g.sup_details.osup_det.txval) : "–"} />
        <Stat label="Input tax credit used" value={itc !== null ? rupees(itc) : "–"} />
        <Stat label="Credit carried forward" value={rupees(carried)} />
        <Stat label="Credit waiting on suppliers" value={rupees(s.itc_deferred_total)} hint={s.itc_deferred_total ? "not claimed until it shows in GSTR-2B" : undefined} />
      </dl>
    </section>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="px-5 py-4">
      <dt className="text-xs text-stone-500">{label}</dt>
      <dd className="num mt-0.5 text-base font-medium">{value}</dd>
      {hint && <dd className="text-[11px] text-stone-400">{hint}</dd>}
    </div>
  );
}

export function Downloads({ c }: { c: CaseView }) {
  const known = FILES.filter((f) => c.outputs[f.key]);
  const extra = Object.entries(c.outputs).filter(([k]) => !FILES.some((f) => f.key === k));
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      {known.map((f) => (
        <a key={f.key} href={client.fileUrl(c.case_id, c.outputs[f.key])} target="_blank" rel="noreferrer" download
          className="group flex items-center justify-between gap-3 rounded-lg border border-stone-200 bg-white px-4 py-3 transition hover:border-ledger-500 hover:bg-ledger-50">
          <span className="min-w-0">
            <span className="block text-sm font-medium">{f.title}</span>
            <span className="block text-xs text-stone-500">{f.what}</span>
            <span className="num block truncate text-[11px] text-stone-400">{c.outputs[f.key]}</span>
          </span>
          <span className="shrink-0 text-stone-400 group-hover:text-ledger-700" aria-hidden>↓</span>
        </a>
      ))}
      {extra.map(([k, name]) => (
        <a key={k} href={client.fileUrl(c.case_id, name)} target="_blank" rel="noreferrer" className="rounded-lg border border-stone-200 bg-white px-4 py-3 text-sm hover:border-ledger-500">{name}</a>
      ))}
    </div>
  );
}

/** Just enough Markdown for the owner note: headings, bold, bullet lists, paragraphs. */
function Md({ text }: { text: string }) {
  const inline = (s: string) => s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : <Fragment key={i}>{p}</Fragment>));
  const blocks: JSX.Element[] = [];
  let list: string[] = [];
  const flush = () => { if (list.length) { blocks.push(<ul key={blocks.length} className="ml-5 list-disc space-y-1">{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = []; } };
  for (const line of text.split("\n")) {
    if (/^\s*[-*] /.test(line)) { list.push(line.replace(/^\s*[-*] /, "")); continue; }
    flush();
    if (line.startsWith("# ")) blocks.push(<h3 key={blocks.length} className="font-serif text-lg font-semibold">{inline(line.slice(2))}</h3>);
    else if (line.startsWith("## ")) blocks.push(<h4 key={blocks.length} className="pt-2 text-sm font-semibold">{inline(line.slice(3))}</h4>);
    else if (line.trim()) blocks.push(<p key={blocks.length}>{inline(line)}</p>);
  }
  flush();
  return <div className="space-y-2 text-sm leading-relaxed text-stone-700">{blocks}</div>;
}

export function OwnerNote({ c }: { c: CaseView }) {
  const [text, setText] = useState<string | null>(null);
  useEffect(() => {
    if (!c.outputs.owner_note) return;
    fetch(client.fileUrl(c.case_id, c.outputs.owner_note)).then((r) => r.text()).then(setText).catch(() => setText(null));
  }, [c.case_id, c.outputs.owner_note]);
  if (!text) return null;
  return <Md text={text} />;
}

export function PnL({ c }: { c: CaseView }) {
  const [rows, setRows] = useState<[string, number][] | null>(null);
  useEffect(() => {
    if (!c.outputs.pnl) return;
    fetch(client.fileUrl(c.case_id, c.outputs.pnl)).then((r) => r.text()).then((t) => {
      setRows(t.trim().split(/\r?\n/).slice(1).map((l) => {
        const at = l.lastIndexOf(",");
        return [l.slice(0, at).replace(/^"|"$/g, ""), Number(l.slice(at + 1))] as [string, number];
      }));
    }).catch(() => setRows(null));
  }, [c.case_id, c.outputs.pnl]);
  if (!rows) return null;
  return (
    <table className="w-full text-sm">
      <tbody>
        {rows.map(([k, v], i) => {
          const last = i === rows.length - 1;
          return (
            <tr key={k} className={last ? "border-t-2 border-ink font-semibold" : "border-t border-stone-100"}>
              <td className="py-1.5">{k}</td>
              <td className={`num py-1.5 text-right ${v < 0 && !last ? "text-stone-600" : ""} ${last && v < 0 ? "text-flag-700" : ""}`}>{rupees(v)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** Runs the independent verifier: code that did not produce the filing re-derives it from the inputs. */
export function VerifyPanel({ c }: { c: CaseView }) {
  const [res, setRes] = useState<VerifyResult | null>(null);
  const [shown, setShown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!res || shown >= res.checks.length) return;
    const t = setTimeout(() => setShown((n) => n + 1), 140);
    return () => clearTimeout(t);
  }, [res, shown]);

  async function run() {
    setBusy(true); setErr(null); setRes(null); setShown(0);
    try { setRes(await client.verify(c.case_id)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }

  const done = res && shown >= res.checks.length;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <button className="btn-primary" onClick={run} disabled={busy}>{busy ? "Verifying…" : res ? "Verify again" : "Verify these returns independently"}</button>
        {done && (
          <span className={`chip ${res.verified ? "bg-ledger-100 text-ledger-700" : "bg-flag-100 text-flag-700"}`}>
            {res.verified ? `Verified: ${res.checks.length} of ${res.checks.length} checks passed` : `${res.checks.filter((x) => !x.passed).length} check(s) failed`}
          </span>
        )}
      </div>
      <p className="text-xs text-stone-500">
        The verifier shares no code with the pipeline. It recomputes both returns with a separate reference calculator, checks them
        against the GSTN schemas, and traces every figure to an uploaded document. Same as <span className="num">make verify</span>.
      </p>
      {res && (
        <ul className="grid gap-1 sm:grid-cols-2">
          {res.checks.slice(0, shown).map((ch) => (
            <li key={ch.check} className="animate-rise flex items-start gap-2 text-sm">
              <span className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold text-white ${ch.passed ? "bg-ledger-500" : "bg-flag-500"}`}>{ch.passed ? "✓" : "×"}</span>
              <span className={ch.passed ? "" : "text-flag-700"}>{ch.check}</span>
            </li>
          ))}
        </ul>
      )}
      {err && <p className="text-sm text-flag-700">{err}</p>}
    </div>
  );
}
