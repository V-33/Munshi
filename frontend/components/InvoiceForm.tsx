"use client";
import { useEffect, useMemo, useState } from "react";
import { checkGstin } from "@/lib/gstin";
import { rupees } from "@/lib/format";
import type { ManualDoc } from "@/lib/types";

type Hsn = Record<string, { description: string; rate: string; uqc: string }>;
type States = Record<string, string>;
type Line = { description: string; hsn: string; qty: string; taxable_value: string; rate_printed: string };
type Biz = { name: string; gstin: string; state_code?: string };

const emptyLine = (): Line => ({ description: "", hsn: "", qty: "1", taxable_value: "", rate_printed: "18" });
const RATES = ["0", "5", "18", "40", "NONGST"];

let refCache: Promise<{ hsn: Hsn; states: States }> | null = null;
function loadReference() {
  refCache ??= Promise.all([
    fetch("/reference/hsn_rates.json").then((r) => r.json()).catch(() => ({})),
    fetch("/reference/states.json").then((r) => r.json()).catch(() => ({})),
  ]).then(([hsn, states]) => ({ hsn, states }));
  return refCache;
}

/** Longest known prefix, the same rule the backend uses (an 8-digit HSN maps to its 4/6-digit heading). */
function lookupHsn(t: Hsn, raw: string) {
  const h = raw.replace(/\D/g, "");
  for (let n = h.length; n >= 4; n--) if (t[h.slice(0, n)]) return t[h.slice(0, n)];
  return null;
}

function GstinHint({ value, states }: { value: string; states: States }) {
  if (!value) return null;
  const r = checkGstin(value, Object.keys(states).length ? states : undefined);
  return <span className={`mt-1 block text-[11px] ${r.ok ? "text-ledger-700" : "text-flag-700"}`}>{r.ok ? `✓ ${r.reason}` : r.reason}</span>;
}

/**
 * The typed form beside the photo: the reviewer keys in what the invoice says. Rates and tax are never typed:
 * the backend takes the rate from the CBIC table by HSN. The hints here (rate lookup, GSTIN check digit, total
 * cross-check) only help the reviewer spot a misread before they approve.
 */
export function InvoiceForm({
  business, busy, onApprove, onReject, prefill, rejectLabel = "Reject: not a bill for this month",
}: {
  business: Biz;
  busy: boolean;
  onApprove: (doc: ManualDoc) => void;
  onReject: () => void;
  prefill?: () => Promise<ManualDoc | null>;
  rejectLabel?: string;
}) {
  const [ref, setRef] = useState<{ hsn: Hsn; states: States }>({ hsn: {}, states: {} });
  const [direction, setDirection] = useState<"purchase" | "sale">("purchase");
  const [title, setTitle] = useState<"invoice" | "credit_note">("invoice");
  const [number, setNumber] = useState("");
  const [date, setDate] = useState("");
  const [partyName, setPartyName] = useState("");
  const [partyGstin, setPartyGstin] = useState("");
  const [pos, setPos] = useState(business.state_code ?? business.gstin.slice(0, 2));
  const [originalNumber, setOriginalNumber] = useState("");
  const [printedTotal, setPrintedTotal] = useState("");
  const [lines, setLines] = useState<Line[]>([emptyLine()]);
  const [tried, setTried] = useState(false);

  useEffect(() => { loadReference().then(setRef); }, []);

  function fill(d: ManualDoc) {
    const sale = d.seller_gstin?.toUpperCase() === business.gstin.toUpperCase();
    setDirection(sale ? "sale" : "purchase");
    setTitle(d.title);
    setNumber(d.number);
    setDate(d.date);
    setPartyName(sale ? d.buyer_name : d.seller_name);
    setPartyGstin((sale ? d.buyer_gstin : d.seller_gstin) ?? "");
    setPos(d.place_of_supply ?? pos);
    setOriginalNumber(d.original_number ?? "");
    setPrintedTotal(d.totals?.total ? String(d.totals.total) : "");
    setLines(d.lines.map((l) => ({ description: l.description, hsn: l.hsn, qty: String(l.qty ?? 1), taxable_value: String(l.taxable_value), rate_printed: String(l.rate_printed ?? "") })));
  }

  const setLine = (i: number, patch: Partial<Line>) => setLines((ls) => ls.map((l, j) => (j === i ? { ...l, ...patch } : l)));

  const intra = (direction === "sale" ? business.gstin.slice(0, 2) : (partyGstin.slice(0, 2) || pos)) === pos;
  const check = useMemo(() => {
    let taxable = 0, tax = 0, unknown = 0;
    for (const l of lines) {
      const v = Number(l.taxable_value) || 0;
      const r = lookupHsn(ref.hsn, l.hsn);
      taxable += v;
      if (!r) { if (l.hsn) unknown += 1; continue; }
      if (r.rate !== "NONGST") tax += (v * Number(r.rate)) / 100;
    }
    return { taxable, tax, total: taxable + tax, unknown };
  }, [lines, ref.hsn]);

  const problems: string[] = [];
  if (!number.trim()) problems.push("invoice number");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) problems.push("date");
  if (!partyName.trim()) problems.push(direction === "purchase" ? "supplier name" : "customer name");
  if (!lines.some((l) => l.hsn && Number(l.taxable_value) > 0)) problems.push("at least one line with an HSN and a value");
  if (title === "credit_note" && !originalNumber.trim()) problems.push("original invoice number");

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setTried(true);
    if (problems.length) return;
    const party = { name: partyName.trim(), gstin: partyGstin.trim().toUpperCase() || null };
    const me = { name: business.name, gstin: business.gstin };
    const doc: ManualDoc = {
      title, number: number.trim(), date,
      seller_name: direction === "purchase" ? party.name : me.name,
      seller_gstin: direction === "purchase" ? party.gstin : me.gstin,
      buyer_name: direction === "purchase" ? me.name : party.name,
      buyer_gstin: direction === "purchase" ? me.gstin : party.gstin,
      place_of_supply: pos || null,
      original_number: title === "credit_note" ? originalNumber.trim() : null,
      lines: lines.filter((l) => l.hsn && Number(l.taxable_value) > 0).map((l) => ({
        description: l.description.trim(), hsn: l.hsn.replace(/\D/g, ""), qty: Number(l.qty) || 0,
        uqc: lookupHsn(ref.hsn, l.hsn)?.uqc ?? "OTH", taxable_value: Number(l.taxable_value).toFixed(2), rate_printed: l.rate_printed,
      })),
      ...(printedTotal ? { totals: { total: Number(printedTotal).toFixed(2) } } : {}),
    };
    onApprove(doc);
  }

  const printed = Number(printedTotal);
  const totalDiff = printedTotal ? Math.abs(printed - check.total) : null;

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-lg border border-stone-300 bg-stone-50 p-0.5 text-xs">
          {(["purchase", "sale"] as const).map((d) => (
            <button type="button" key={d} onClick={() => setDirection(d)}
              className={`rounded-md px-3 py-1.5 font-medium ${direction === d ? "bg-white shadow-sm" : "text-stone-500"}`}>
              {d === "purchase" ? "Bill from a supplier" : "Our sales invoice"}
            </button>
          ))}
        </div>
        {prefill && (
          <button type="button" className="btn-ghost btn-sm" onClick={async () => { const d = await prefill(); if (d) fill(d); }}>
            Fill from the answer key
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3">
        <label className="label">Document
          <select className="input mt-1" value={title} onChange={(e) => setTitle(e.target.value as "invoice" | "credit_note")}>
            <option value="invoice">Tax invoice</option>
            <option value="credit_note">Credit note</option>
          </select>
        </label>
        <label className="label">{title === "credit_note" ? "Credit note no." : "Invoice no."}
          <input className={`input num mt-1 ${tried && !number.trim() ? "input-bad" : ""}`} value={number} onChange={(e) => setNumber(e.target.value)} placeholder="e.g. CS/6008" autoFocus />
        </label>
        <label className="label">Date
          <input type="date" className={`input num mt-1 ${tried && !date ? "input-bad" : ""}`} value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        <label className="label">Place of supply
          <select className="input mt-1" value={pos} onChange={(e) => setPos(e.target.value)}>
            {Object.entries(ref.states).map(([code, name]) => <option key={code} value={code}>{code} · {name}</option>)}
            {!ref.states[pos] && <option value={pos}>{pos}</option>}
          </select>
        </label>
        {title === "credit_note" && (
          <label className="label col-span-2">Against original invoice no.
            <input className="input num mt-1" value={originalNumber} onChange={(e) => setOriginalNumber(e.target.value)} />
          </label>
        )}
        <label className="label">{direction === "purchase" ? "Supplier name" : "Customer name"}
          <input className={`input mt-1 ${tried && !partyName.trim() ? "input-bad" : ""}`} value={partyName} onChange={(e) => setPartyName(e.target.value)} />
        </label>
        <label className="label">{direction === "purchase" ? "Supplier GSTIN" : "Customer GSTIN (blank for B2C)"}
          <input className="input num mt-1 uppercase" maxLength={15} value={partyGstin} onChange={(e) => setPartyGstin(e.target.value.toUpperCase())} placeholder="15 characters" />
          <GstinHint value={partyGstin} states={ref.states} />
        </label>
      </div>
      <p className="text-[11px] text-stone-500">
        {direction === "purchase" ? "Billed to" : "Issued by"} {business.name} (<span className="num">{business.gstin}</span>) ·{" "}
        {intra ? "intra-state: CGST + SGST" : "inter-state: IGST"}
      </p>

      <div>
        <div className="mb-1 flex items-center justify-between">
          <span className="label">Line items</span>
          <button type="button" className="btn-ghost btn-sm" onClick={() => setLines((ls) => [...ls, emptyLine()])}>+ Add line</button>
        </div>
        <div className="space-y-2">
          {lines.map((l, i) => {
            const r = lookupHsn(ref.hsn, l.hsn);
            const rateDiffers = r && l.rate_printed && r.rate !== l.rate_printed;
            return (
              <div key={i} className="rounded-lg border border-stone-200 bg-stone-50/60 p-2">
                <div className="flex items-center gap-2">
                  <span className="num w-4 shrink-0 text-center text-[11px] text-stone-400">{i + 1}</span>
                  <input className="input" placeholder="Description" value={l.description} onChange={(e) => setLine(i, { description: e.target.value })} aria-label={`Line ${i + 1} description`} />
                  <button type="button" className="shrink-0 px-1 text-lg leading-none text-stone-400 hover:text-flag-700 disabled:opacity-30" disabled={lines.length === 1}
                    onClick={() => setLines((ls) => ls.filter((_, j) => j !== i))} aria-label={`Remove line ${i + 1}`} title="Remove line">×</button>
                </div>
                <div className="mt-2 grid grid-cols-[1fr_0.7fr_1.4fr_1fr] gap-2 pl-6 pr-7">
                  <label className="label">HSN
                    <input className={`input num mt-0.5 px-2 ${l.hsn && !r ? "input-bad" : ""}`} inputMode="numeric" value={l.hsn} onChange={(e) => setLine(i, { hsn: e.target.value })} />
                  </label>
                  <label className="label">Qty
                    <input className="input num mt-0.5 px-2" inputMode="decimal" value={l.qty} onChange={(e) => setLine(i, { qty: e.target.value })} />
                  </label>
                  <label className="label">Taxable ₹
                    <input className="input num mt-0.5 px-2" inputMode="decimal" value={l.taxable_value} onChange={(e) => setLine(i, { taxable_value: e.target.value })} />
                  </label>
                  <label className="label">GST printed
                    <select className="input mt-0.5 px-2" value={l.rate_printed} onChange={(e) => setLine(i, { rate_printed: e.target.value })}>
                      {RATES.map((x) => <option key={x} value={x}>{x === "NONGST" ? "Non-GST" : `${x}%`}</option>)}
                    </select>
                  </label>
                </div>
                {l.hsn && (
                  <p className={`mt-1.5 pl-6 text-[11px] ${!r || rateDiffers ? "text-flag-700" : "text-stone-500"}`}>
                    {!r ? `HSN ${l.hsn} is not in Munshi's rate table. Check the photo; if it is right, Munshi will ask how to treat it.`
                      : rateDiffers ? `${r.description}: the schedule rate is ${r.rate}%, but the bill prints ${l.rate_printed}%. Munshi applies ${r.rate}% and flags it.`
                        : `${r.description} · schedule rate ${r.rate === "NONGST" ? "non-GST" : `${r.rate}%`}`}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="grid gap-3 rounded-lg bg-stone-50 p-3 text-sm">
        <div className="space-y-0.5">
          <div className="flex justify-between"><span className="text-stone-500">Taxable</span><span className="num">{rupees(check.taxable)}</span></div>
          <div className="flex justify-between"><span className="text-stone-500">GST at schedule rate</span><span className="num">{rupees(check.tax)}</span></div>
          <div className="flex justify-between font-medium"><span>Expected total</span><span className="num">{rupees(check.total)}</span></div>
        </div>
        <label className="label">Total printed on the bill
          <input className="input num mt-1" inputMode="decimal" placeholder="optional" value={printedTotal} onChange={(e) => setPrintedTotal(e.target.value)} />
          {totalDiff !== null && (
            <span className={`mt-1 block text-[11px] ${totalDiff <= Math.max(1, lines.length) ? "text-ledger-700" : "text-flag-700"}`}>
              {totalDiff <= Math.max(1, lines.length) ? "✓ matches the lines you keyed" : `differs by ${rupees(totalDiff)}: check a line`}
            </span>
          )}
        </label>
      </div>

      {tried && problems.length > 0 && <p className="text-sm text-flag-700">Still needed: {problems.join(", ")}.</p>}

      <div className="flex flex-wrap gap-2 border-t border-stone-100 pt-4">
        <button className="btn-primary" disabled={busy}>{busy ? "Saving…" : "Approve entry"}</button>
        <button type="button" className="btn-danger" disabled={busy} onClick={onReject}>{rejectLabel}</button>
      </div>
    </form>
  );
}
