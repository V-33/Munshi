import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Munshi",
  description: "Monthly books and GST returns for small businesses, closed by agents and checked by people.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-stone-200 bg-white">
          <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
            <a href="/" className="text-lg font-semibold tracking-tight">Munshi</a>
            <span className="text-xs text-stone-500">Books and GST, closed for you</span>
          </div>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
