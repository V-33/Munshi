"use client";
import { useEffect, useState } from "react";
import { fileName } from "@/lib/format";

const isImage = (p: string) => /\.(jpe?g|png|webp|gif)$/i.test(p);
const isPdf = (p: string) => /\.pdf$/i.test(p);

/** An uploaded document: photos with zoom and rotate, PDFs in the browser's viewer, CSV/JSON as text. */
export function DocViewer({ url, path, compact = false }: { url: string; path: string; compact?: boolean }) {
  const [zoom, setZoom] = useState(1);
  const [rot, setRot] = useState(0);
  const [text, setText] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setZoom(1); setRot(0); setText(null); setFailed(false);
    if (!isImage(path) && !isPdf(path)) {
      fetch(url).then((r) => (r.ok ? r.text() : Promise.reject())).then(setText).catch(() => setFailed(true));
    }
  }, [url, path]);

  const height = compact ? "h-[340px]" : "h-[calc(100vh-220px)] min-h-[420px]";
  return (
    <div className="flex flex-col overflow-hidden rounded-xl border border-stone-200 bg-stone-100">
      <div className="flex items-center justify-between gap-2 border-b border-stone-200 bg-white px-3 py-2">
        <span className="num truncate text-xs text-stone-600" title={path}>{fileName(path)}</span>
        <div className="flex shrink-0 items-center gap-1">
          {isImage(path) && (
            <>
              <button className="btn-ghost btn-sm" onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))} aria-label="Zoom out">−</button>
              <span className="num w-10 text-center text-xs text-stone-500">{Math.round(zoom * 100)}%</span>
              <button className="btn-ghost btn-sm" onClick={() => setZoom((z) => Math.min(4, z + 0.25))} aria-label="Zoom in">+</button>
              <button className="btn-ghost btn-sm" onClick={() => setRot((r) => (r + 90) % 360)} aria-label="Rotate">⟳</button>
            </>
          )}
          <a className="btn-ghost btn-sm" href={url} target="_blank" rel="noreferrer">Open</a>
        </div>
      </div>
      <div className={`${height} overflow-auto`}>
        {failed ? (
          <p className="p-6 text-sm text-stone-500">This document could not be loaded.</p>
        ) : isImage(path) ? (
          <div className="flex min-h-full items-start justify-center p-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={url} alt={`Uploaded document ${fileName(path)}`} onError={() => setFailed(true)}
              onClick={() => setZoom((z) => (z > 1 ? 1 : 2))} title="Click to zoom"
              style={{ width: `${zoom * 100}%`, maxWidth: "none", transform: `rotate(${rot}deg)` }}
              className={`origin-center rounded bg-white shadow transition-transform ${zoom > 1 ? "cursor-zoom-out" : "cursor-zoom-in"}`} />
          </div>
        ) : isPdf(path) ? (
          <object data={`${url}#view=FitH`} type="application/pdf" aria-label={fileName(path)} className="h-full w-full bg-white">
            <div className="p-6 text-sm text-stone-600">
              This browser does not show PDFs inline. <a className="font-medium text-ledger-700 underline" href={url} target="_blank" rel="noreferrer">Open {fileName(path)}</a>
            </div>
          </object>
        ) : (
          <pre className="num whitespace-pre-wrap p-4 text-xs">{text ?? "Loading…"}</pre>
        )}
      </div>
    </div>
  );
}

/** A bank statement line looked up by its reference, with the lines either side for context. */
export function BankLine({ url, refNo }: { url: string; refNo: string }) {
  const [rows, setRows] = useState<string[][] | null>(null);
  const [header, setHeader] = useState<string[]>([]);
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch(url).then((r) => (r.ok ? r.text() : Promise.reject())).then((t) => {
      const lines = t.trim().split(/\r?\n/).map((l) => l.split(","));
      setHeader(lines[0]);
      setRows(lines.slice(1));
    }).catch(() => setErr(true));
  }, [url]);
  if (err) return <p className="text-sm text-stone-500">The bank statement could not be loaded.</p>;
  if (!rows) return <p className="text-sm text-stone-500">Loading the bank statement…</p>;
  const refCol = header.findIndex((h) => /ref/i.test(h));
  const cols = header.map((h, i) => i).filter((i) => !/balance/i.test(header[i]));
  const at = rows.findIndex((r) => r[refCol] === refNo);
  const shown = at < 0 ? rows.slice(0, 8) : rows.slice(Math.max(0, at - 3), at + 4);
  return (
    <div className="overflow-hidden rounded-xl border border-stone-200 bg-white">
      <div className="border-b border-stone-200 px-3 py-2 text-xs text-stone-600">Bank statement, around reference <span className="num">{refNo}</span></div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="bg-stone-50 text-left text-stone-500">{cols.map((i) => <th key={i} className="px-2 py-2 font-medium">{header[i]}</th>)}</tr></thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={i} className={r[refCol] === refNo ? "bg-flag-50 font-semibold text-flag-700" : "border-t border-stone-100"}>
                {cols.map((j) => <td key={j} className={`px-2 py-2 ${/narration/i.test(header[j]) ? "font-sans" : "num whitespace-nowrap"} ${/withdrawal|deposit/i.test(header[j]) ? "text-right" : ""}`}>{r[j]}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
