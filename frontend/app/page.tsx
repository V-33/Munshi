"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { API, FORCE_REPLAY, REPLAYS, client } from "@/lib/api";
import { replay } from "@/lib/replay";
import { checkGstin } from "@/lib/gstin";
import { STEPS } from "@/lib/steps";
import { useApiHealth } from "@/components/ModeBadge";

const ARCHETYPES = [
  { key: "electronics", label: "Electronics shop" },
  { key: "kirana", label: "General store" },
  { key: "d2c_apparel", label: "Online clothing seller" },
  { key: "it_services", label: "IT services firm" },
];

function kindOf(name: string) {
  const n = name.toLowerCase();
  if (/2b/.test(n) && n.endsWith(".json")) return "GSTR-2B";
  if (/bank|statement/.test(n) && n.endsWith(".csv")) return "Bank statement";
  if (/register|sales/.test(n) && n.endsWith(".csv")) return "Sales register";
  if (/\.(pdf|jpe?g|png)$/.test(n)) return "Invoice";
  return "Other";
}

export default function Home() {
  const router = useRouter();
  const health = useApiHealth();
  const live = health === "live";
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [gstin, setGstin] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => { router.prefetch("/cases/replay-sample-month"); }, [router]);

  function go(id: string) { router.push(`/cases/${id}?play=1`); }

  async function runSample() {
    setError(null);
    if (!live) { go(replay.newId("sample-month")); return; }
    setBusy("sample");
    try {
      // the same business-month as the recording, run fresh through the live pipeline
      const v = await client.sample("electronics", 101);
      go(v.case_id);
    } catch {
      go(replay.newId("sample-month")); // never stall a demo: fall back to the recorded run
    }
  }

  async function runArchetype(a: string, hard = false) {
    setBusy(hard ? "hard" : a); setError(null);
    try { go((await client.sample(a, undefined, hard)).case_id); } catch (e) { setError((e as Error).message); setBusy(null); }
  }

  async function upload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!files.length) { setError("Add the month's files first."); return; }
    const form = new FormData(e.currentTarget);
    form.delete("files");
    files.forEach((f) => form.append("files", f));
    setBusy("upload"); setError(null);
    try { go((await client.upload(form)).case_id); } catch (err) { setError((err as Error).message); setBusy(null); }
  }

  const g = gstin ? checkGstin(gstin) : null;
  const uploadsOff = !API || FORCE_REPLAY || health === "offline";

  return (
    <div className="space-y-14">
      <section className="grid items-center gap-10 pt-4 lg:grid-cols-[1.2fr_1fr]">
        <div>
          <p className="eyebrow text-ledger-700">An AI-run bookkeeping and GST firm</p>
          <h1 className="mt-3 font-serif text-4xl font-semibold leading-tight sm:text-5xl">
            Send us your month.<br />Get back books and GST returns, ready to file.
          </h1>
          <p className="mt-4 max-w-xl text-lg text-stone-600">
            Munshi&apos;s agents read every bill, reconcile your bank, and compute GSTR-1 and GSTR-3B. A person looks only at the few
            things that need judgment, and every figure can be checked by code that didn&apos;t produce it.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <button className="btn-primary px-6 py-3 text-base" onClick={runSample} disabled={!!busy}>
              {busy === "sample" ? "Starting…" : "Close a sample month"}
            </button>
            <a href="#start" className="btn-ghost px-5 py-3 text-base">Upload your own</a>
          </div>
          <p className="mt-3 text-xs text-stone-500">
            {live ? "Runs live on the API, with a synthetic electronics shop's November." : health === "waking" ? "The API is waking up; until it answers, the sample replays a recorded run." : "Replays a recorded run of the real pipeline. No sign-up, no keys."}
          </p>
        </div>
        <div className="card relative overflow-hidden p-0">
          <div className="border-b border-stone-100 px-5 py-3 text-xs text-stone-500">What happens to one month</div>
          <ol className="divide-y divide-stone-100">
            {STEPS.map((s, i) => (
              <li key={s.key} className="flex items-start gap-3 px-5 py-2.5">
                <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${s.key === "review" ? "bg-flag-100 text-flag-700" : "bg-ledger-100 text-ledger-700"}`}>{i + 1}</span>
                <span className="text-sm"><span className="font-medium">{s.agent}.</span> <span className="text-stone-600">{s.does}</span></span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {[
          ["Code calculates, models read", "A model may read an HSN code off a photo. The tax rate always comes from the CBIC schedule, and every rupee is added up in plain code."],
          ["People only where it matters", "An invalid GSTIN, a bill missing from GSTR-2B, a payment with no invoice: these go to a person. Routine lines close on their own."],
          ["Verify it yourself", "An independent verifier recomputes both returns with a separate calculator and traces every figure to a source document."],
        ].map(([t, d]) => (
          <div key={t} className="card"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm text-stone-600">{d}</p></div>
        ))}
      </section>

      <section id="start" className="scroll-mt-20 space-y-4">
        <h2 className="font-serif text-2xl font-semibold">Start a month</h2>
        <div className="grid gap-4 lg:grid-cols-[1fr_1.3fr]">
          <div className="card space-y-4">
            <div>
              <h3 className="font-semibold">Recorded sample months</h3>
              <p className="mt-1 text-sm text-stone-600">Synthetic businesses with messy photos and planted problems. Always available.</p>
            </div>
            {REPLAYS.map((r) => (
              <button key={r.name} onClick={() => go(replay.newId(r.name))}
                className="block w-full rounded-lg border border-stone-200 px-4 py-3 text-left transition hover:border-ledger-500 hover:bg-ledger-50">
                <span className="block text-sm font-medium">{r.label}</span>
                <span className="block text-xs text-stone-500">{r.blurb}</span>
              </button>
            ))}
            {live && (
              <div className="border-t border-stone-100 pt-4">
                <h3 className="text-sm font-semibold">Or generate a fresh month, live</h3>
                <div className="mt-2 flex flex-wrap gap-2">
                  {ARCHETYPES.map((a) => (
                    <button key={a.key} className="btn-ghost btn-sm" disabled={!!busy} onClick={() => runArchetype(a.key)}>
                      {busy === a.key ? "Generating…" : a.label}
                    </button>
                  ))}
                </div>
                <button className="btn-ghost btn-sm mt-3 border-flag-200 text-flag-700 hover:bg-flag-50" disabled={!!busy}
                  onClick={() => runArchetype(ARCHETYPES[Math.floor(Math.random() * ARCHETYPES.length)].key, true)}>
                  {busy === "hard" ? "Generating…" : "Try a tricky month"}
                </button>
                <p className="mt-1 text-[11px] text-stone-500">Wrong printed tax, last month&apos;s bill, refunds, a payee under another trade name, twin bills.</p>
              </div>
            )}
          </div>

          <form className="card space-y-4" onSubmit={upload}>
            <div>
              <h3 className="font-semibold">Upload your own month</h3>
              <p className="mt-1 text-sm text-stone-600">Invoices as PDFs or photos, the bank statement CSV, the sales register CSV and the GSTR-2B JSON.</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <label className="label">Business name<input name="name" required className="input mt-1" /></label>
              <label className="label">GSTIN
                <input name="gstin" required value={gstin} maxLength={15} onChange={(e) => setGstin(e.target.value.toUpperCase())} className={`input num mt-1 ${g && gstin.length === 15 && !g.ok ? "input-bad" : ""}`} />
                {g && <span className={`mt-1 block text-[11px] ${g.ok ? "text-ledger-700" : "text-stone-500"}`}>{g.ok ? "✓ valid GSTIN" : g.reason}</span>}
              </label>
              <label className="label">Month<input name="period" type="month" required defaultValue="2026-11" className="input mt-1" /></label>
            </div>
            <div
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); setFiles((f) => [...f, ...Array.from(e.dataTransfer.files)]); }}
              onClick={() => input.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed px-4 py-6 text-center transition ${drag ? "border-ledger-500 bg-ledger-50" : "border-stone-300 hover:border-stone-400"}`}>
              <p className="text-sm font-medium">Drop the month&apos;s files here, or click to choose</p>
              <p className="text-xs text-stone-500">PDF, JPG, PNG, CSV, JSON</p>
              <input ref={input} type="file" multiple className="hidden" onChange={(e) => setFiles((f) => [...f, ...Array.from(e.target.files ?? [])])} />
            </div>
            {files.length > 0 && (
              <ul className="flex max-h-32 flex-wrap gap-1.5 overflow-auto">
                {files.map((f, i) => (
                  <li key={i} className="chip bg-stone-100 text-stone-700">
                    <span className="text-stone-400">{kindOf(f.name)}</span> {f.name}
                    <button type="button" className="ml-1 text-stone-400 hover:text-flag-700" onClick={() => setFiles((fs) => fs.filter((_, j) => j !== i))} aria-label={`Remove ${f.name}`}>×</button>
                  </li>
                ))}
              </ul>
            )}
            <div className="flex flex-wrap items-center gap-3">
              <button className="btn-primary" disabled={!!busy || uploadsOff}>{busy === "upload" ? "Uploading…" : "Close my month"}</button>
              {uploadsOff && <span className="text-xs text-stone-500">Uploads need the live API, which is not connected here. Try a recorded sample.</span>}
            </div>
          </form>
        </div>
        {error && <p className="text-sm text-flag-700">{error}</p>}
      </section>
    </div>
  );
}
