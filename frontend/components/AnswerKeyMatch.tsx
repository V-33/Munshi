"use client";
import { useEffect, useState } from "react";
import { Kit, loadKit } from "@/lib/kit";
import { rupees } from "@/lib/format";
import type { CaseView } from "@/lib/types";

/** For an upload of the demo kit: Munshi's figure next to the answer key's, computed before any document existed. */
export function AnswerKeyMatch({ c }: { c: CaseView }) {
  const [kit, setKit] = useState<Kit | null>(null);
  useEffect(() => { loadKit().then(setKit); }, []);
  if (!kit || !c.summary || kit.gstin !== c.business.gstin || kit.period !== c.business.period) return null;
  const ours = c.summary.cash_payable_total;
  const diff = Math.abs(ours - kit.expected_cash_payable);
  const ok = diff < 0.005;
  return (
    <section className={`animate-rise flex flex-wrap items-center justify-between gap-4 rounded-xl border p-5 ${ok ? "border-ledger-200 bg-ledger-50" : "border-flag-200 bg-flag-50"}`}>
      <div>
        <p className={`eyebrow ${ok ? "text-ledger-700" : "text-flag-700"}`}>Checked against the demo kit&apos;s answer key</p>
        <p className="mt-1 text-sm text-stone-700">
          The answer key was computed by a separate reference calculator before a single document was written. Munshi never saw it.
        </p>
      </div>
      <div className="flex items-center gap-6 font-mono text-sm">
        <div><p className="font-sans text-xs text-stone-500">Answer key</p>{rupees(kit.expected_cash_payable)}</div>
        <div><p className="font-sans text-xs text-stone-500">Munshi</p>{rupees(ours)}</div>
        <span className={`chip ${ok ? "bg-ledger-500 text-white" : "bg-flag-500 text-white"}`}>{ok ? "Exact match ✓" : `Off by ${rupees(diff)}`}</span>
      </div>
    </section>
  );
}
