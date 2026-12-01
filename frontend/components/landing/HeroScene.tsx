"use client";
import { useRef } from "react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(useGSAP);

/**
 * The hero's looping story, in about twelve seconds: a month of messy paper lands on the desk, the agents read it,
 * a copy is thrown out, one photo goes to a person, everything stacks into a ledger, and the ledger becomes a
 * GSTR-3B figure with a verified stamp. The figures are the recorded sample month's.
 */
export function HeroScene() {
  const root = useRef<HTMLDivElement>(null);

  useGSAP(() => {
    const q = gsap.utils.selector(root);
    const mm = gsap.matchMedia();

    mm.add("(prefers-reduced-motion: reduce)", () => {
      gsap.set(q(".doc, .ledger"), { autoAlpha: 0 });
      gsap.set(q(".ret"), { autoAlpha: 1 });
      gsap.set(q(".stamp"), { autoAlpha: 1, rotation: -8 });
      q(".amount").forEach((el) => (el.textContent = "1,33,941.04"));
    });

    mm.add("(prefers-reduced-motion: no-preference)", () => {
      const docs = q(".doc");
      const spots = [
        { x: -150, y: -96, r: -9 }, { x: 70, y: -122, r: 6 }, { x: 152, y: 24, r: 10 },
        { x: -118, y: 104, r: -4 }, { x: 64, y: 118, r: 3 },
      ];
      const from = [
        { x: -520, y: -260 }, { x: 420, y: -380 }, { x: 560, y: 80 }, { x: -560, y: 300 }, { x: 260, y: 420 },
      ];
      const counter = { v: 0 };
      const amount = q(".amount");
      const tl = gsap.timeline({ repeat: -1, repeatDelay: 0.6, defaults: { ease: "power3.out" } });

      tl.set(q(".ledger, .ret, .stamp, .beam"), { autoAlpha: 0 })
        .set(q(".lrow"), { autoAlpha: 0, x: -16 })
        .set(q(".tag"), { autoAlpha: 0, scale: 0.4 })
        .set(q(".strike"), { scaleX: 0 })
        .set(q(".flagring"), { autoAlpha: 0 })
        .set(q(".flag-ok"), { autoAlpha: 0 })
        .set(q(".flag-ask"), { autoAlpha: 1 })
        .set(q(".wa"), { filter: "grayscale(0)" })
        .set(counter, { v: 0 })
        .add(() => amount.forEach((el) => (el.textContent = "0.00")))
        .fromTo(docs,
          { x: (i) => from[i].x, y: (i) => from[i].y, rotation: (i) => spots[i].r * 4, autoAlpha: 0, scale: 0.9 },
          { x: (i) => spots[i].x, y: (i) => spots[i].y, rotation: (i) => spots[i].r, autoAlpha: 1, scale: 1, duration: 1, stagger: 0.12 })
        // the agents read: a scan beam sweeps the desk and each document gets its reading
        .fromTo(q(".beam"), { yPercent: -60, autoAlpha: 0 }, { yPercent: 560, autoAlpha: 1, duration: 1.3, ease: "none" }, "+=0.1")
        .to(q(".beam"), { autoAlpha: 0, duration: 0.2 })
        .to(q(".tag"), { autoAlpha: 1, scale: 1, duration: 0.45, stagger: 0.14, ease: "back.out(2.4)" }, "-=1.2")
        // the WhatsApp forward is a byte-for-byte copy: struck out
        .to(q(".strike"), { scaleX: 1, duration: 0.35, ease: "power2.inOut" }, "+=0.2")
        .to(q(".wa"), { filter: "grayscale(1)", autoAlpha: 0.45, duration: 0.4 }, "<")
        // the photo needs a person; a reviewer approves the keyed entry
        .to(q(".flagring"), { autoAlpha: 1, duration: 0.3 }, "+=0.15")
        .fromTo(q(".flagring"), { scale: 1 }, { scale: 1.04, duration: 0.35, repeat: 3, yoyo: true, ease: "sine.inOut" }, "<")
        .to(q(".flag-ask"), { autoAlpha: 0, duration: 0.2 }, "+=0.1")
        .to(q(".flag-ok"), { autoAlpha: 1, duration: 0.3 }, "<")
        .to(q(".flagring"), { borderColor: "#2f7a55", duration: 0.3 }, "<")
        // everything stacks into the ledger
        .to(docs, { x: 0, y: 0, rotation: 0, scale: 0.35, autoAlpha: 0, duration: 0.6, stagger: 0.06, ease: "power2.in" }, "+=0.5")
        .fromTo(q(".ledger"), { autoAlpha: 0, scale: 0.92, y: 10 }, { autoAlpha: 1, scale: 1, y: 0, duration: 0.5 }, "-=0.2")
        .to(q(".lrow"), { autoAlpha: 1, x: 0, duration: 0.35, stagger: 0.09 }, "-=0.2")
        .to(q(".ledger"), { autoAlpha: 0, scale: 0.96, y: -12, duration: 0.45, ease: "power2.in" }, "+=1")
        // and the ledger becomes the return
        .fromTo(q(".ret"), { autoAlpha: 0, y: 24, scale: 0.96 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.6 })
        .to(counter, {
          v: 133941.04, duration: 1.4, ease: "power2.out",
          onUpdate: () => amount.forEach((el) => (el.textContent = counter.v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }))),
        }, "-=0.2")
        .fromTo(q(".stamp"), { autoAlpha: 0, scale: 2.4, rotation: -28 }, { autoAlpha: 1, scale: 1, rotation: -8, duration: 0.5, ease: "back.out(2.2)" }, "-=0.15")
        .to(q(".ret"), { autoAlpha: 0, y: -16, duration: 0.5, ease: "power2.in" }, "+=2.6");
    });
  }, { scope: root });

  return (
    <div ref={root} className="relative mx-auto -my-10 h-[440px] w-full max-w-[520px] scale-[0.72] select-none sm:my-0 sm:h-[480px] sm:scale-100" aria-hidden>
      {/* a sheet of ledger paper under everything */}
      <div className="absolute inset-6 rounded-3xl border border-white/10 bg-[linear-gradient(transparent_31px,rgba(255,255,255,.06)_32px)] bg-[length:100%_32px]" />

      <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2">
        {/* 1. photographed purchase bill: the one a person keys in */}
        <div className="doc invisible absolute -left-[84px] -top-[104px] w-[168px]">
          <div className="relative rounded-md bg-[#efefe9] p-3 shadow-2xl shadow-black/40" style={{ filter: "contrast(.95) blur(.2px)" }}>
            <div className="flagring absolute -inset-1.5 rounded-lg border-2 border-flag-500" />
            <p className="font-sans text-[9px] font-extrabold tracking-wide text-stone-800">TAX INVOICE</p>
            <p className="text-[8px] font-bold text-stone-700">Chakrabarti Suppliers</p>
            <p className="font-mono text-[6px] text-stone-500">GSTIN 24OJGCD9546Z2ZH</p>
            <div className="mt-2 space-y-1">{[70, 90, 60, 80].map((w, i) => <div key={i} className="h-1 rounded bg-stone-300" style={{ width: `${w}%` }} />)}</div>
            <p className="mt-2 text-right font-mono text-[7px] font-bold text-stone-700">Total 2,63,074.16</p>
            <div className="tag absolute -right-3 -top-3 rounded-full bg-flag-500 px-2 py-0.5 text-[9px] font-semibold text-white shadow">
              <span className="flag-ask">Needs a person</span>
              <span className="flag-ok absolute inset-0 flex items-center justify-center rounded-full bg-ledger-500">Keyed ✓</span>
            </div>
          </div>
        </div>

        {/* 2. digital PDF sales invoice */}
        <div className="doc invisible absolute -left-[80px] -top-[110px] w-[160px] rounded-md bg-white p-3 shadow-2xl shadow-black/40">
          <div className="flex items-center justify-between"><p className="text-[9px] font-extrabold text-ledger-700">INVOICE</p><p className="font-mono text-[7px] text-stone-400">INV/2627/0102</p></div>
          <p className="text-[7px] text-stone-500">Ganesan Enterprises</p>
          <div className="mt-2 space-y-1">{[85, 65, 75].map((w, i) => <div key={i} className="h-1 rounded bg-stone-200" style={{ width: `${w}%` }} />)}</div>
          <div className="mt-2 flex justify-between font-mono text-[7px] text-stone-600"><span>IGST 18%</span><span>7,21,027.20</span></div>
          <span className="tag absolute -right-3 -top-3 rounded-full bg-ledger-500 px-2 py-0.5 text-[9px] font-semibold text-white shadow">PDF text ✓</span>
        </div>

        {/* 3. WhatsApp forward: a copy of a bill already uploaded */}
        <div className="doc wa invisible absolute -left-[70px] -top-[80px] w-[140px] rounded-xl bg-[#dcf8c6] p-2 shadow-2xl shadow-black/40">
          <div className="rounded-md bg-[#efefe9] p-2">
            <div className="space-y-1">{[80, 60, 70].map((w, i) => <div key={i} className="h-1 rounded bg-stone-300" style={{ width: `${w}%` }} />)}</div>
          </div>
          <p className="mt-1 font-mono text-[7px] text-stone-600">IMG_wa_03_copy.pdf</p>
          <p className="text-right text-[7px] text-stone-500">11:42 ✓✓</p>
          <div className="strike absolute left-2 right-2 top-1/2 h-0.5 origin-left bg-flag-500" />
          <span className="tag absolute -right-3 -top-3 rounded-full bg-stone-700 px-2 py-0.5 text-[9px] font-semibold text-white shadow">Copy, discarded</span>
        </div>

        {/* 4. bank statement */}
        <div className="doc invisible absolute -left-[105px] -top-[44px] w-[210px] rounded-md bg-white p-2.5 shadow-2xl shadow-black/40">
          <p className="text-[8px] font-bold text-stone-700">Bank statement · Nov</p>
          {[["12-11", "UPI DR GANG ENTERPRI", "13,017.00", true], ["12-11", "NEFT DR CHARABARTI", "2,18,242.18", false], ["13-11", "NEFT DR GANESH MKT", "4,07,198.18", false]].map(([d, n, a, odd], i) => (
            <div key={i} className={`mt-1 flex justify-between gap-2 font-mono text-[6.5px] ${odd ? "text-flag-700" : "text-stone-600"}`}><span>{d}</span><span className="flex-1 truncate">{n}</span><span>{a}</span></div>
          ))}
          <span className="tag absolute -right-3 -top-3 rounded-full bg-ledger-500 px-2 py-0.5 text-[9px] font-semibold text-white shadow">38 of 41 matched</span>
        </div>

        {/* 5. GSTR-2B download */}
        <div className="doc invisible absolute -left-[78px] -top-[48px] w-[156px] rounded-md bg-[#1f2937] p-2.5 font-mono text-[7px] leading-relaxed text-sky-200 shadow-2xl shadow-black/40">
          <p className="text-stone-400">gstr2b.json</p>
          <p>{"{ \"ctin\": \"24OJGC…\","}</p>
          <p>{"  \"inum\": \"CS/6008\","}</p>
          <p>{"  \"txval\": 222944.2 }"}</p>
          <span className="tag absolute -right-3 -top-3 rounded-full bg-ledger-500 px-2 py-0.5 font-sans text-[9px] font-semibold text-white shadow">In 2B ✓</span>
        </div>

        {/* the scan beam */}
        <div className="beam invisible absolute -left-[230px] -top-[200px] h-16 w-[460px] bg-gradient-to-b from-transparent via-emerald-300/30 to-transparent">
          <div className="absolute inset-x-0 top-1/2 h-px bg-emerald-200/80 shadow-[0_0_12px_2px_rgba(110,231,183,.6)]" />
        </div>

        {/* the ledger */}
        <div className="ledger invisible absolute -left-[190px] -top-[120px] w-[380px] rounded-xl bg-paper p-4 text-ink shadow-2xl shadow-black/40">
          <div className="flex items-baseline justify-between"><p className="font-serif text-base font-semibold">Ledger · November</p><p className="font-mono text-[10px] text-stone-500">49 documents</p></div>
          <div className="mt-2 grid grid-cols-[52px_1fr_44px_80px] gap-x-2 border-b border-stone-300 pb-1 text-[9px] font-semibold uppercase tracking-wide text-stone-500"><span>Date</span><span>Party</span><span>HSN</span><span className="text-right">Taxable</span></div>
          {[["02 Nov", "Ganesan Enterprises", "8528", "6,11,040.00"], ["06 Nov", "Chakrabarti Suppliers", "8443", "2,22,000.00"], ["12 Nov", "Gang Enterprises", "—", "13,017.00"], ["17 Nov", "Hans Enterprises", "8517", "36,980.00"], ["24 Nov", "Chakrabarti Suppliers", "8443", "2,22,944.20"]].map((r, i) => (
            <div key={i} className="lrow grid grid-cols-[52px_1fr_44px_80px] gap-x-2 border-b border-stone-200 py-1.5 font-mono text-[10px]">
              <span className="text-stone-500">{r[0]}</span><span className="truncate font-sans">{r[1]}</span><span>{r[2]}</span><span className="text-right">{r[3]}</span>
            </div>
          ))}
        </div>

        {/* the return */}
        <div className="ret invisible absolute -left-[170px] -top-[110px] w-[340px] rounded-2xl bg-paper p-6 text-ink shadow-2xl shadow-black/50">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-stone-500">GSTR-3B · November 2026</p>
          <p className="mt-1 text-sm text-stone-600">GST to pay in cash</p>
          <p className="mt-1 font-mono text-[34px] font-semibold leading-none tracking-tight">₹<span className="amount">1,33,941.04</span></p>
          <div className="mt-4 grid grid-cols-3 gap-2 border-t border-stone-200 pt-3 font-mono text-[11px]">
            <div><p className="font-sans text-[10px] text-stone-500">IGST</p>0.00</div>
            <div><p className="font-sans text-[10px] text-stone-500">CGST</p>50,597.06</div>
            <div><p className="font-sans text-[10px] text-stone-500">SGST</p>83,343.98</div>
          </div>
          <div className="stamp invisible absolute -right-4 -top-5 rotate-[-8deg] rounded-lg border-[3px] border-ledger-500 bg-paper/90 px-3 py-1 text-center font-sans text-ledger-700 shadow-lg">
            <p className="text-[13px] font-extrabold uppercase tracking-widest">Verified</p>
            <p className="font-mono text-[10px]">12 / 12 checks</p>
          </div>
        </div>
      </div>
    </div>
  );
}
