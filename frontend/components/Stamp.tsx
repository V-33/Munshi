"use client";
import { useRef } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(useGSAP);

export type StampInfo = { text: string; sub?: string; tone: "ok" | "no"; n: number };

/** A rubber stamp that lands on the document when a reviewer decides, then lifts away. */
export function Stamp({ s }: { s: StampInfo | null }) {
  const el = useRef<HTMLDivElement>(null);
  useGSAP(() => {
    if (!s || !el.current) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    gsap.timeline()
      .fromTo(el.current, { autoAlpha: 0, scale: reduce ? 1 : 2.6, rotation: reduce ? -10 : -32 }, { autoAlpha: 1, scale: 1, rotation: -10, duration: reduce ? 0.01 : 0.38, ease: "back.out(2.4)" })
      .to(el.current, { autoAlpha: 0, scale: 0.96, duration: 0.4, delay: 0.75, ease: "power2.in" });
  }, { dependencies: [s?.n] });
  if (!s) return null;
  const c = s.tone === "ok" ? "border-ledger-500 text-ledger-700" : "border-flag-500 text-flag-700";
  return (
    <div className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center">
      <div ref={el} className={`invisible rounded-xl border-[5px] bg-white/85 px-6 py-3 text-center shadow-2xl backdrop-blur-sm ${c}`}>
        <p className="font-sans text-3xl font-extrabold uppercase tracking-[0.2em]">{s.text}</p>
        {s.sub && <p className="font-mono text-xs">{s.sub}</p>}
      </div>
    </div>
  );
}
