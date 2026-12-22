"use client";
import { useState } from "react";
import { client } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { CaseView } from "@/lib/types";

const KIND: Record<string, string> = {
  sales_invoice: "Sale", credit_note_issued: "Credit note issued", purchase_invoice: "Purchase", credit_note_received: "Credit note received",
};
const STATUS: Record<string, string> = {
  active: "bg-ledger-100 text-ledger-700", discarded: "bg-stone-100 text-stone-500", duplicate: "bg-flag-100 text-flag-700", needs_manual: "bg-flag-100 text-flag-700",
};
const method = (m: string | null) => !m ? "" : m === "parser" ? "PDF text" : m === "register" ? "sales register" : m === "manual" ? "keyed by reviewer" : m.startsWith("llm:") ? m.slice(4) : m;

/** Every document the agents read: how it was read, what it is, and where it ended up. */
export function Documents({ c }: { c: CaseView }) {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState<"files" | "all">("files");
  const rows = (c.documents_detail ?? []).filter((r) => filter === "all" || r.file && !r.key.startsWith("register:"));
  if (!c.documents_detail?.length) return null;
  return (
    <section className="card">
      <button className="flex w-full items-center justify-between text-left" onClick={() => setOpen((o) => !o)}>
        <h2 className="font-semibold">Documents Munshi read <span className="font-normal text-stone-500">({c.documents_detail.length})</span></h2>
        <span className="text-xs text-stone-500">{open ? "Hide" : "Show"}</span>
      </button>
      {open && (
        <div className="mt-3 space-y-2">
          <div className="flex gap-1 text-xs">
            {(["files", "all"] as const).map((f) => (
              <button key={f} onClick={() => setFilter(f)} className={`rounded-md px-2 py-1 ${filter === f ? "bg-ink text-white" : "bg-stone-100 text-stone-600"}`}>
                {f === "files" ? "Invoice files" : "Including sales register bills"}
              </button>
            ))}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead><tr className="text-left text-stone-500">
                <th className="py-1.5 pr-2 font-medium">Document</th><th className="pr-2 font-medium">Party</th><th className="pr-2 font-medium">Kind</th>
                <th className="pr-2 text-right font-medium">Total</th><th className="pr-2 font-medium">Read by</th><th className="font-medium">Status</th>
              </tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.key} className="border-t border-stone-100 align-top">
                    <td className="py-1.5 pr-2">
                      {r.file ? <a className="num text-ledger-700 hover:underline" href={client.inputUrl(c.case_id, r.file.split("#")[0])} target="_blank" rel="noreferrer">{r.number || r.file}</a> : <span className="num">{r.number}</span>}
                      <div className="num text-stone-400">{r.date}</div>
                    </td>
                    <td className="pr-2">{r.party}</td>
                    <td className="pr-2 text-stone-600">{r.kind ? KIND[r.kind] ?? r.kind : ""}</td>
                    <td className="num pr-2 text-right">{r.total != null && r.total !== "" ? rupees(Number(r.total)) : ""}</td>
                    <td className="pr-2 text-stone-600">
                      {method(r.method)}
                      {r.second_read && <div className={`text-[11px] ${r.second_read === "unavailable" ? "text-flag-700" : "text-stone-400"}`}>{r.second_read === "unavailable" ? "read once" : `checked by ${r.second_read}`}</div>}
                    </td>
                    <td>
                      <span className={`chip ${STATUS[r.status] ?? "bg-stone-100"}`}>{r.status.replace("_", " ")}</span>
                      {r.flags?.map((f, i) => <div key={i} className="mt-0.5 text-[11px] text-flag-700">{f}</div>)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
