"use client";
import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import type { VerifyResult } from "@/lib/types";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const CMD = "make verify CASE=sample-month";

/** `make verify` played when it scrolls into view, using the recorded sample month's real verifier output. */
export function VerifyTerminal() {
  const root = useRef<HTMLDivElement>(null);
  const [checks, setChecks] = useState<VerifyResult["checks"]>([]);

  useEffect(() => {
    fetch("/replay/sample-month/verify.json").then((r) => r.json()).then((v: VerifyResult) => setChecks(v.checks)).catch(() => setChecks([]));
  }, []);

  useGSAP(() => {
    if (!checks.length) return;
    const q = gsap.utils.selector(root);
    const typed = q(".typed")[0];
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: reduce)", () => {
      typed.textContent = CMD;
      gsap.set(q(".line, .final"), { autoAlpha: 1 });
    });
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      const s = { n: 0 };
      gsap.set(q(".line, .final"), { autoAlpha: 0 });
      gsap.timeline({ scrollTrigger: { trigger: root.current, start: "top 70%", once: true } })
        .to(s, { n: CMD.length, duration: 1.1, ease: "none", onUpdate: () => { typed.textContent = CMD.slice(0, Math.round(s.n)); } })
        .to(q(".line"), { autoAlpha: 1, duration: 0.05, stagger: 0.13 }, "+=0.25")
        .fromTo(q(".final"), { autoAlpha: 0, y: 6 }, { autoAlpha: 1, y: 0, duration: 0.4, ease: "back.out(2)" }, "+=0.2");
    });
  }, { scope: root, dependencies: [checks] });

  return (
    <div ref={root} className="overflow-hidden rounded-2xl border border-white/10 bg-[#0b1510] shadow-2xl shadow-black/40">
      <div className="flex items-center gap-1.5 border-b border-white/10 px-4 py-2.5">
        <span className="h-2.5 w-2.5 rounded-full bg-[#ff5f57]" /><span className="h-2.5 w-2.5 rounded-full bg-[#febc2e]" /><span className="h-2.5 w-2.5 rounded-full bg-[#28c840]" />
        <span className="ml-3 font-mono text-[11px] text-white/40">munshi — verifier</span>
      </div>
      <div className="min-h-[340px] p-5 font-mono text-[12.5px] leading-relaxed text-emerald-50/90">
        <p><span className="text-emerald-400">$</span> <span className="typed" /><span className="ml-0.5 inline-block h-3.5 w-1.5 translate-y-0.5 animate-pulse bg-emerald-300/80" /></p>
        {checks.map((c) => (
          <p key={c.check} className="line">
            <span className={c.passed ? "text-emerald-400" : "text-red-400"}>{c.passed ? "PASS" : "FAIL"}</span> <span className="text-white/75">{c.check}</span>
          </p>
        ))}
        {checks.length > 0 && (
          <p className="final mt-3 inline-block rounded bg-emerald-400/15 px-2 py-0.5 font-semibold text-emerald-300">
            VERIFIED · {checks.filter((c) => c.passed).length} of {checks.length} checks · no pipeline code used
          </p>
        )}
      </div>
    </div>
  );
}
