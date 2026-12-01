import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";
import { Fraunces, JetBrains_Mono, Manrope } from "next/font/google";
import { ModeBadge } from "@/components/ModeBadge";

const display = Fraunces({ subsets: ["latin"], variable: "--font-display", axes: ["opsz", "SOFT"], display: "swap" });
const sans = Manrope({ subsets: ["latin"], variable: "--font-sans", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap" });

export const metadata: Metadata = {
  title: "Munshi: books and GST, closed for you",
  description: "Monthly books and GST returns for small businesses, closed by agents and checked by people.",
};

function Logo() {
  return (
    <span className="flex items-center gap-2">
      <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ledger-700 font-serif text-base font-bold text-white">म</span>
      <span className="font-serif text-lg font-semibold tracking-tight">Munshi</span>
    </span>
  );
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${sans.variable} ${mono.variable}`}>
      <body className="min-h-screen">
        <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/90 backdrop-blur">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
            <Link href="/" aria-label="Munshi home"><Logo /></Link>
            <div className="flex items-center gap-3">
              <ModeBadge />
              <Link href="/#start" className="btn-ghost btn-sm hidden sm:inline-flex">New month</Link>
            </div>
          </div>
        </header>
        <main>{children}</main>
        <footer className="mx-auto max-w-6xl px-4 pb-10 pt-4 text-xs text-stone-400">
          Munshi prepares returns for a person to sign off; it does not file on the GST portal. All sample data is synthetic.
        </footer>
      </body>
    </html>
  );
}
