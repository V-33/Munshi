"use client";
import { useRef } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(useGSAP);

const LINES = [["Send", "us", "your", "month."], ["Get", "back", "books", "and"], ["GST", "returns,"], ["ready", "to", "file."]];

export function HeroCopy({ busy, onSample, note }: { busy: boolean; onSample: () => void; note: string }) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(() => {
    const q = gsap.utils.selector(root);
    gsap.matchMedia().add("(prefers-reduced-motion: no-preference)", () => {
      gsap.timeline({ defaults: { ease: "power4.out" } })
        .fromTo(q(".w"), { yPercent: 110 }, { yPercent: 0, duration: 1, stagger: 0.06 })
        .fromTo(q(".fade"), { autoAlpha: 0, y: 16 }, { autoAlpha: 1, y: 0, duration: 0.7, stagger: 0.1 }, "-=0.6");
    });
  }, { scope: root });

  return (
    <div ref={root}>
      <p className="fade inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-emerald-200">
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-300" /> An AI-run bookkeeping and GST firm
      </p>
      <h1 className="mt-6 font-serif text-[44px] font-semibold leading-[1.02] tracking-tight sm:text-6xl lg:text-[62px]">
        {LINES.map((line, i) => (
          <span key={i} className="block overflow-hidden pb-1">
            {line.map((w, j) => (
              <span key={j} className={`w inline-block ${i >= 2 ? "italic text-emerald-200" : ""}`}>{w}{j < line.length - 1 ? " " : ""}</span>
            ))}
          </span>
        ))}
      </h1>
      <p className="fade mt-6 max-w-xl text-lg text-ledger-100/85">
        Munshi&apos;s agents read every bill, reconcile your bank and compute GSTR-1 and GSTR-3B. A person looks only at what needs
        judgment, and every figure can be checked by code that didn&apos;t produce it.
      </p>
      <div className="fade mt-8 flex flex-wrap items-center gap-3">
        <button onClick={onSample} disabled={busy}
          className="group inline-flex items-center gap-2 rounded-xl bg-paper px-6 py-3.5 text-base font-semibold text-ledger-900 shadow-lg shadow-black/30 transition hover:-translate-y-0.5 hover:bg-white disabled:opacity-60">
          {busy ? "Starting…" : "Close a sample month"}
          <span className="transition group-hover:translate-x-1">→</span>
        </button>
        <a href="#start" className="rounded-xl border border-white/20 px-5 py-3.5 text-base font-medium text-paper transition hover:bg-white/10">Upload your own</a>
      </div>
      <p className="fade mt-3 text-xs text-ledger-100/60">{note}</p>
    </div>
  );
}
