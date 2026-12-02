import { unzipSync } from "fflate";

export type Kit = { name: string; gstin: string; period: string; business_type?: string; expected_cash_payable: number };

let kitP: Promise<Kit | null> | null = null;
/** The demo kit's business details and its answer key's figure (public/demo-kit/kit.json, made by `make kit`). */
export function loadKit() {
  kitP ??= fetch("/demo-kit/kit.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return kitP;
}

const MIME: Record<string, string> = { pdf: "application/pdf", jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", csv: "text/csv", json: "application/json" };

/**
 * Turn dropped files into the files to upload: a .zip is opened in the browser and its documents taken out,
 * skipping the answer key, READMEs and macOS clutter, so the answer key can never reach the pipeline.
 */
export async function expandFiles(list: File[]): Promise<File[]> {
  const out: File[] = [];
  for (const f of list) {
    if (!f.name.toLowerCase().endsWith(".zip")) { out.push(f); continue; }
    const entries = unzipSync(new Uint8Array(await f.arrayBuffer()));
    for (const [path, data] of Object.entries(entries)) {
      const parts = path.split("/");
      const name = parts[parts.length - 1];
      const ext = name.split(".").pop()?.toLowerCase() ?? "";
      if (!name || path.endsWith("/") || parts.includes("answer_key") || parts.includes("__MACOSX") || name.startsWith(".") || !MIME[ext]) continue;
      out.push(new File([data], name, { type: MIME[ext] }));
    }
  }
  return out;
}
