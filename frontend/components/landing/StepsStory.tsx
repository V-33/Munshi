"use client";
import { useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import { STEPS } from "@/lib/steps";

gsap.registerPlugin(ScrollTrigger, useGSAP);

/** What each step hands to the next, drawn small. Figures are from the recorded sample month. */
function Artifact({ k }: { k: string }) {
  const mono = "font-mono text-[12px]";
  switch (k) {
    case "intake":
      return (
        <ul className={`space-y-1.5 ${mono}`}>
          {[["purchase_01.pdf … purchase_13.pdf", "Invoice", "bg-ledger-100 text-ledger-700"], ["purchase_08.jpg", "Photo", "bg-ledger-100 text-ledger-700"], ["IMG_wa_03_copy.pdf", "Copy of purchase_03", "bg-flag-100 text-flag-700"], ["bank_statement.csv", "Bank, 41 lines", "bg-sky-100 text-sky-800"], ["gstr2b.json", "GSTR-2B", "bg-sky-100 text-sky-800"], ["sales_register.csv", "POS register", "bg-sky-100 text-sky-800"]].map(([f, t, c]) => (
            <li key={f} className="flex items-center justify-between gap-3"><span className="truncate">{f}</span><span className={`shrink-0 rounded-full px-2 py-0.5 font-sans text-[11px] font-semibold ${c}`}>{t}</span></li>
          ))}
        </ul>
      );
    case "extract":
      return (
        <div className={`space-y-1 ${mono}`}>
          {[["number", "CS/6008"], ["date", "2026-11-24"], ["seller_gstin", "24OJGCD9546Z2ZH"], ["lines[0].hsn", "8443"], ["lines[0].taxable", "113793.00"], ["lines[1].hsn", "8528"], ["method", "pdf text · or Gemini vision for photos"]].map(([a, b]) => (
            <div key={a} className="flex justify-between gap-4 border-b border-dashed border-stone-200 py-0.5"><span className="text-stone-500">{a}</span><span>{b}</span></div>
          ))}
        </div>
      );
    case "categorise":
      return (
        <div className={`space-y-2 ${mono}`}>
          <div className="rounded-lg bg-stone-50 p-3"><span className="text-stone-500">HSN</span> 8443 <span className="text-stone-400">→</span> Printers <span className="text-stone-400">→</span> <b>18%</b><div className="mt-1 font-sans text-[11px] text-stone-500">rate from data/hsn_rates.csv, CBIC notification 9/2025-CT(Rate)</div></div>
          <div className="rounded-lg bg-stone-50 p-3">UPI DR GANG ENTERPRI <span className="text-stone-400">→</span> Purchases, no invoice</div>
          <p className="font-sans text-[12px] text-stone-600">The model may pick an HSN. It never picks a rate.</p>
        </div>
      );
    case "reconcile":
      return (
        <div className={`space-y-2 ${mono}`}>
          {[["NEFT DR CHARABARTI SUPPLIE", "CS/5465 + CS/1991", "split payment"], ["NEFT CR GANESAN ENTRPRI", "INV/2627/0101", "fuzzy name"], ["UPI DR GANG ENTERPRI", "—", "no invoice"]].map(([b, d, n]) => (
            <div key={b} className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
              <span className="truncate rounded bg-sky-50 px-2 py-1">{b}</span><span className={n === "no invoice" ? "text-flag-500" : "text-ledger-500"}>{n === "no invoice" ? "✕" : "⇄"}</span>
              <span className={`truncate rounded px-2 py-1 ${n === "no invoice" ? "bg-flag-50 text-flag-700" : "bg-ledger-50"}`}>{d} <span className="font-sans text-[10px] text-stone-500">{n}</span></span>
            </div>
          ))}
        </div>
      );
    case "review":
      return (
        <div className="space-y-3">
          <p className="text-[14px]">₹13,017.00 paid on 12 Nov to &lsquo;UPI DR GANG ENTERPRI&rsquo; has no invoice. What was it?</p>
          <div className="flex flex-wrap gap-2 text-[12px]">
            <span className="rounded-lg bg-ledger-700 px-3 py-1.5 font-semibold text-white">Business purchase, no credit</span>
            <span className="rounded-lg border border-stone-300 px-3 py-1.5">Owner drawings</span>
            <span className="rounded-lg border border-stone-300 px-3 py-1.5">I&apos;ll get the bill</span>
          </div>
          <p className="text-[12px] text-stone-500">3 of 89 items needed a person this month.</p>
        </div>
      );
    case "tax":
      return (
        <table className={`w-full ${mono}`}>
          <tbody>
            {[["3.1(a) outward taxable", "31,08,432.08"], ["ITC available", "4,25,576.74"], ["IGST credit → CGST, SGST", "set-off in code"], ["Cash payable", "1,33,941.04"]].map(([a, b], i) => (
              <tr key={a} className={i === 3 ? "border-t-2 border-ink font-bold" : "border-t border-stone-100"}><td className="py-1 font-sans">{a}</td><td className="text-right">{b}</td></tr>
            ))}
          </tbody>
        </table>
      );
    case "qa":
      return (
        <ul className="space-y-1 text-[12px]">
          {["GSTR-1 = GSTR-3B 3.1(a)", "Tax type follows place of supply", "Net ITC ≤ ITC available", "Credit only on bills in 2B", "Every document traces to a file", "No blocking item left open"].map((c) => (
            <li key={c} className="flex items-center gap-2"><span className="flex h-4 w-4 items-center justify-center rounded-full bg-ledger-500 text-[9px] font-bold text-white">✓</span>{c}</li>
          ))}
        </ul>
      );
    default:
      return (
        <div className="grid grid-cols-2 gap-2 text-[12px]">
          {["gstr1.json", "gstr3b.json", "ledger.csv", "pnl.csv", "owner_note.md", "review_log.json"].map((f) => (
            <div key={f} className="flex items-center justify-between rounded-lg border border-stone-200 px-3 py-2 font-mono">{f}<span className="text-stone-400">↓</span></div>
          ))}
        </div>
      );
  }
}

/** The eight steps, told on scroll: the rail fills, the active step lifts, and its artifact appears beside it. */
export function StepsStory() {
  const root = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);

  useGSAP(() => {
    const q = gsap.utils.selector(root);
    q(".step").forEach((el, i) => {
      ScrollTrigger.create({ trigger: el, start: "top 55%", end: "bottom 55%", onToggle: (s) => s.isActive && setActive(i) });
    });
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.fromTo(q(".rail-fill"), { scaleY: 0 }, { scaleY: 1, ease: "none", scrollTrigger: { trigger: q(".steps")[0], start: "top 55%", end: "bottom 55%", scrub: 0.4 } });
    });
  }, { scope: root });

  useGSAP(() => {
    gsap.fromTo(".artifact-card", { autoAlpha: 0, y: 14 }, { autoAlpha: 1, y: 0, duration: 0.45, ease: "power3.out" });
  }, { scope: root, dependencies: [active] });

  const s = STEPS[active];
  return (
    <div ref={root} className="grid gap-10 lg:grid-cols-[1fr_1fr]">
      <div className="steps relative min-w-0">
        <div className="absolute bottom-6 left-[15px] top-6 w-0.5 bg-stone-200" />
        <div className="rail-fill absolute bottom-6 left-[15px] top-6 w-0.5 origin-top bg-ledger-500" />
        {STEPS.map((st, i) => (
          <div key={st.key} className="step relative flex min-h-[22vh] items-start gap-5 py-6 lg:min-h-[28vh]">
            <span className={`relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 font-mono text-xs font-bold transition-all duration-300 ${i <= active ? (st.key === "review" ? "border-flag-500 bg-flag-500 text-white" : "border-ledger-700 bg-ledger-700 text-white") : "border-stone-300 bg-paper text-stone-400"} ${i === active ? "scale-110" : ""}`}>{i + 1}</span>
            <div className={`min-w-0 flex-1 transition-opacity duration-300 ${i === active ? "opacity-100" : "opacity-45"}`}>
              <p className={`text-xs font-semibold uppercase tracking-[0.18em] ${st.key === "review" ? "text-flag-700" : "text-ledger-700"}`}>{st.key === "review" ? "A person" : st.key === "tax" ? "Plain code" : "Agent"}</p>
              <h3 className="mt-1 font-serif text-3xl font-semibold">{st.agent}</h3>
              <p className="mt-2 max-w-md text-stone-600">{st.does}.</p>
              <div className="mt-4 overflow-x-auto rounded-xl border border-stone-200 bg-white p-4 shadow-sm lg:hidden"><Artifact k={st.key} /></div>
            </div>
          </div>
        ))}
      </div>
      <div className="hidden lg:block">
        <div className="sticky top-[22vh]">
          <div className="artifact-card rounded-2xl border border-stone-200 bg-white p-8 text-[105%] shadow-[0_30px_60px_-30px_rgba(15,46,31,.35)]">
            <div className="mb-4 flex items-center justify-between">
              <span className="font-mono text-xs text-stone-400">step {active + 1} / {STEPS.length}</span>
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${s.key === "review" ? "bg-flag-100 text-flag-700" : "bg-ledger-100 text-ledger-700"}`}>{s.agent}</span>
            </div>
            <Artifact k={s.key} />
          </div>
        </div>
      </div>
    </div>
  );
}
