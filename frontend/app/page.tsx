"use client";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { API, FORCE_REPLAY, REPLAYS, client } from "@/lib/api";
import { replay } from "@/lib/replay";
import { checkGstin } from "@/lib/gstin";
import { Kit, expandFiles, loadKit } from "@/lib/kit";
import { useApiHealth } from "@/components/ModeBadge";
import { HeroScene } from "@/components/landing/HeroScene";
import { HeroCopy } from "@/components/landing/HeroCopy";
import { StepsStory } from "@/components/landing/StepsStory";
import { VerifyTerminal } from "@/components/landing/VerifyTerminal";
import { Reveal } from "@/components/landing/Reveal";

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
  const [deleted, setDeleted] = useState(false);
  useEffect(() => {
    if (!window.location.search.includes("deleted")) return;
    setDeleted(true);
    window.history.replaceState(null, "", window.location.pathname);
  }, []);
  const [gstin, setGstin] = useState("");
  const [bizName, setBizName] = useState("");
  const [period, setPeriod] = useState("2026-11");
  const [bizType, setBizType] = useState("");
  const [kit, setKit] = useState<Kit | null>(null);
  useEffect(() => { loadKit().then(setKit); }, []);
  async function addFiles(list: File[]) {
    try { const got = await expandFiles(list); setFiles((f) => [...f, ...got]); }
    catch { setError("That zip could not be opened."); }
  }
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
    <div>
      {/* hero */}
      <section className="relative overflow-hidden bg-ledger-900 text-paper">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(60%_60%_at_75%_40%,rgba(47,122,85,.45),transparent_70%)]" />
        <div className="pointer-events-none absolute inset-0 opacity-[.07] [background-image:linear-gradient(rgba(255,255,255,.6)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.6)_1px,transparent_1px)] [background-size:48px_48px]" />
        <div className="relative mx-auto grid max-w-6xl items-center gap-6 px-4 pb-16 pt-14 lg:grid-cols-[1.15fr_1fr] lg:pb-24 lg:pt-20">
          <HeroCopy
            busy={busy === "sample"}
            onSample={runSample}
            note={live ? "Runs live on the API: a synthetic electronics shop's November." : health === "waking" ? "The API is waking up; until it answers, the sample replays a recorded run." : "Replays a recorded run of the real pipeline. No sign-up, no keys."}
          />
          <HeroScene />
        </div>
      </section>

      {/* proof band */}
      <Reveal className="border-b border-stone-200 bg-white">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-y-8 px-4 py-10 sm:grid-cols-4">
          {[
            ["8", "steps, each with narrow tools", ""],
            ["12", "independent checks on every return", ""],
            ["0", "sums done by a language model", ""],
            ["0", "spent on models: free tiers only", "₹"],
          ].map(([n, label, pre]) => (
            <div key={label} className="reveal px-2">
              <p className="font-serif text-5xl font-semibold tracking-tight text-ledger-700">{pre}<span className="count" data-to={n}>{n}</span></p>
              <p className="mt-1 max-w-[14rem] text-sm text-stone-600">{label}</p>
            </div>
          ))}
        </div>
      </Reveal>

      {/* the story */}
      <section className="mx-auto max-w-6xl px-4 py-20">
        <Reveal className="max-w-2xl">
          <p className="reveal eyebrow text-ledger-700">How a month closes</p>
          <h2 className="reveal mt-3 font-serif text-4xl font-semibold leading-tight sm:text-5xl">Seven agents do the work. A person makes the calls.</h2>
          <p className="reveal mt-4 text-lg text-stone-600">Each step has one job and narrow tools. Anything that needs judgment stops at a person instead of being guessed.</p>
        </Reveal>
        <div className="mt-12"><StepsStory /></div>
      </section>

      {/* verification */}
      <section className="bg-ledger-900 text-paper">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-20 lg:grid-cols-[1fr_1.15fr]">
          <Reveal>
            <p className="reveal eyebrow text-emerald-300/80">Don&apos;t trust it. Check it.</p>
            <h2 className="reveal mt-3 font-serif text-4xl font-semibold leading-tight sm:text-5xl">The code that makes a return never grades it.</h2>
            <ul className="mt-6 space-y-4 text-ledger-100">
              {[
                ["Two calculators, no shared code.", "The pipeline computes tax in integer paise; a separate reference calculator recomputes it in decimals. They must agree to the paisa."],
                ["Official shapes.", "GSTR-1 and GSTR-3B are checked against JSON Schemas built from the GSTN formats."],
                ["Every figure has a source.", "Each ledger line traces to an uploaded file by its hash, and every decision a person made is in the review log."],
              ].map(([t, d]) => (
                <li key={t} className="reveal"><p className="font-semibold text-paper">{t}</p><p className="mt-0.5 text-sm text-ledger-100/80">{d}</p></li>
              ))}
            </ul>
          </Reveal>
          <VerifyTerminal />
        </div>
      </section>

      {/* start */}
      <section id="start" className="mx-auto max-w-6xl scroll-mt-16 space-y-6 px-4 py-20">
        <Reveal>
          <p className="reveal eyebrow text-ledger-700">Try it</p>
          <h2 className="reveal mt-3 font-serif text-4xl font-semibold">Close a month now</h2>
        </Reveal>
        <div className="grid gap-4 lg:grid-cols-[1fr_1.3fr]">
          <div className="card space-y-4">
            <div>
              <h3 className="font-semibold">Recorded sample months</h3>
              <p className="mt-1 text-sm text-stone-600">Synthetic businesses with messy photos and planted problems. Always available.</p>
            </div>
            {REPLAYS.map((r) => (
              <button key={r.name} onClick={() => go(replay.newId(r.name))}
                className="group block w-full rounded-xl border border-stone-200 px-4 py-3 text-left transition hover:-translate-y-0.5 hover:border-ledger-500 hover:bg-ledger-50 hover:shadow-md">
                <span className="flex items-center justify-between text-sm font-semibold">{r.label}<span className="text-stone-300 transition group-hover:translate-x-1 group-hover:text-ledger-700">→</span></span>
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
            {deleted && <p className="rounded-lg bg-ledger-50 px-3 py-2 text-xs text-ledger-900">The case and its files were deleted from the server.</p>}
            <div>
              <h3 className="font-semibold">Upload your own month</h3>
              <p className="mt-1 text-sm text-stone-600">Invoices as PDFs or photos, the bank statement CSV, the sales register CSV and the GSTR-2B JSON.</p>
            </div>
            {kit && (
              <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg bg-ledger-50 px-3 py-2.5 text-xs text-ledger-900">
                <span className="font-semibold">No files handy?</span>
                <a href="/demo-kit/munshi-demo-month.zip" download className="font-semibold text-ledger-700 underline underline-offset-2">Download a demo month (.zip)</a>
                <button type="button" className="font-semibold text-ledger-700 underline underline-offset-2"
                  onClick={() => { setBizName(kit.name); setGstin(kit.gstin); setPeriod(kit.period); setBizType(kit.business_type ?? ""); }}>Use the demo kit&apos;s details</button>
                <span className="w-full text-stone-600">Synthetic business, with an answer key. For a real photo, print one invoice from the zip and add a phone picture of it.</span>
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <input type="hidden" name="business_type" value={bizType} />
              <label className="label">Business name<input name="name" required value={bizName} onChange={(e) => setBizName(e.target.value)} className="input mt-1" /></label>
              <label className="label">GSTIN
                <input name="gstin" required value={gstin} maxLength={15} onChange={(e) => setGstin(e.target.value.toUpperCase())} className={`input num mt-1 ${g && gstin.length === 15 && !g.ok ? "input-bad" : ""}`} />
                {g && <span className={`mt-1 block text-[11px] ${g.ok ? "text-ledger-700" : "text-stone-500"}`}>{g.ok ? "✓ valid GSTIN" : g.reason}</span>}
              </label>
              <label className="label">Month<input name="period" type="month" required value={period} onChange={(e) => setPeriod(e.target.value)} className="input mt-1" /></label>
            </div>
            <div
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); addFiles(Array.from(e.dataTransfer.files)); }}
              onClick={() => input.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed px-4 py-8 text-center transition ${drag ? "scale-[1.01] border-ledger-500 bg-ledger-50" : "border-stone-300 hover:border-stone-400"}`}>
              <p className="text-sm font-medium">Drop the month&apos;s files here, or click to choose</p>
              <p className="text-xs text-stone-500">PDF, JPG, PNG, CSV, JSON, or one .zip of them all</p>
              <input ref={input} type="file" multiple className="hidden" onChange={(e) => { addFiles(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
            </div>
            <div role="note" className="rounded-lg border border-flag-200 bg-flag-50 px-3 py-2.5 text-xs text-stone-700">
              <span className="font-semibold text-flag-700">This is a demo. Upload sample or synthetic bills, not real ones.</span>{" "}
              Files are read by free AI model tiers (Google&apos;s free Gemini tier may use inputs to improve its models), are kept only
              in the server&apos;s temporary storage, and are erased when it restarts. You can delete a case yourself once it closes.{" "}
              <a href="https://github.com/V-33/Munshi/blob/main/docs/privacy.md" target="_blank" rel="noreferrer" className="font-semibold underline underline-offset-2">How Munshi handles data</a>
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
