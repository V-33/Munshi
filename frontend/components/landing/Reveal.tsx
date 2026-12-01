"use client";
import { useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(ScrollTrigger, useGSAP);

/** Children marked .reveal rise into place as the section scrolls into view; .count elements count up to data-to. */
export function Reveal({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(() => {
    const q = gsap.utils.selector(root);
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.fromTo(q(".reveal"), { autoAlpha: 0, y: 28 }, {
        autoAlpha: 1, y: 0, duration: 0.8, ease: "power3.out", stagger: 0.09,
        scrollTrigger: { trigger: root.current, start: "top 80%", once: true },
      });
      q(".count").forEach((el) => {
        const to = Number(el.getAttribute("data-to") || 0);
        const o = { v: 0 };
        el.textContent = "0";
        gsap.to(o, {
          v: to, duration: 1.6, ease: "power2.out",
          scrollTrigger: { trigger: el, start: "top 85%", once: true },
          onUpdate: () => { el.textContent = Math.round(o.v).toLocaleString("en-IN"); },
        });
      });
    });
  }, { scope: root });
  return <div ref={root} className={className}>{children}</div>;
}
