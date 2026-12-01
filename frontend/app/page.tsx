"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { API, CaseView, api } from "@/lib/api";

const SAMPLES = [
  { key: "kirana", label: "General store" },
  { key: "d2c_apparel", label: "Online clothing seller" },
  { key: "electronics", label: "Electronics and repair shop" },
  { key: "it_services", label: "Small IT services firm" },
];

export default function Home() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [gstin, setGstin] = useState("");
  const [gstinState, setGstinState] = useState<null | { valid: boolean; reason: string }>(null);

  async function sample(archetype: string) {
    setBusy(true); setError(null);
    try {
      const seed = Math.floor(Math.random() * 100000);
      const c = await api<CaseView>(`/cases/sample?archetype=${archetype}&seed=${seed}`, { method: "POST" });
      router.push(`/cases/${c.case_id}`);
    } catch (e) { setError(String(e)); setBusy(false); }
  }

  async function checkGstin(v: string) {
    setGstin(v.toUpperCase());
    if (v.length === 15) setGstinState(await api(`/gstin/${v.toUpperCase()}`));
    else setGstinState(null);
  }

  async function upload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setError(null);
    try {
      const r = await fetch(`${API}/cases`, { method: "POST", body: new FormData(e.currentTarget) });
      if (!r.ok) throw new Error(await r.text());
      const c: CaseView = await r.json();
      router.push(`/cases/${c.case_id}`);
    } catch (err) { setError(String(err)); setBusy(false); }
  }

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-3xl font-semibold tracking-tight">Send us your month. Get back filing-ready GST returns.</h1>
        <p className="mt-2 max-w-2xl text-stone-600">
          Upload your invoices, bank statement and GSTR-2B. Munshi&apos;s agents read every bill, reconcile your bank,
          compute GSTR-1 and GSTR-3B, and ask you only about the few things that need a person.
        </p>
      </section>

      <section className="card">
        <h2 className="font-semibold">Try a sample month</h2>
        <p className="mt-1 text-sm text-stone-600">A synthetic business-month, with messy photos and a few planted problems.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {SAMPLES.map((s) => (
            <button key={s.key} className="btn-ghost" disabled={busy} onClick={() => sample(s.key)}>{s.label}</button>
          ))}
        </div>
      </section>

      <form className="card space-y-4" onSubmit={upload}>
        <h2 className="font-semibold">Upload your own month</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="text-sm">Business name
            <input name="name" required className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
          </label>
          <label className="text-sm">GSTIN
            <input name="gstin" required value={gstin} onChange={(e) => checkGstin(e.target.value)} maxLength={15}
              className="num mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
            {gstinState && (
              <span className={`text-xs ${gstinState.valid ? "text-ledger-700" : "text-flag-500"}`}>
                {gstinState.valid ? "Valid GSTIN" : `Not valid: ${gstinState.reason}`}
              </span>
            )}
          </label>
          <label className="text-sm">Month
            <input name="period" type="month" required defaultValue="2026-11" className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2" />
          </label>
        </div>
        <label className="block text-sm">Invoices (PDF or photos), bank statement CSV, sales register CSV, GSTR-2B JSON
          <input name="files" type="file" multiple required className="mt-1 block w-full text-sm" />
        </label>
        <button className="btn-primary" disabled={busy}>{busy ? "Working..." : "Close my month"}</button>
      </form>
      {error && <p className="text-sm text-flag-500">{error}</p>}
    </div>
  );
}
