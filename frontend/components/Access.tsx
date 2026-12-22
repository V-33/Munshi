"use client";
import { useState } from "react";
import { client } from "@/lib/api";
import { caseLink, getKey } from "@/lib/keys";
import type { CaseView } from "@/lib/types";

/** Owner only: the private link back to this case, and keys for named reviewers. */
export function Access({ c, onChange }: { c: CaseView; onChange: () => void }) {
  const [name, setName] = useState("");
  const [made, setMade] = useState<{ name: string; link: string } | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const own = getKey(c.case_id);

  async function copy(text: string, what: string) {
    try { await navigator.clipboard.writeText(text); setCopied(what); } catch { setCopied(null); }
  }

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      const r = await client.invite(c.case_id, name);
      setMade({ name: r.name, link: caseLink(c.case_id, r.key) });
      setName("");
      onChange();
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }

  async function remove(n: string) {
    setErr(null);
    try { await client.uninvite(c.case_id, n); if (made?.name === n) setMade(null); onChange(); } catch (e) { setErr((e as Error).message); }
  }

  return (
    <section className="card space-y-4">
      <div>
        <h2 className="font-semibold">Who can open this case</h2>
        <p className="mt-1 text-sm text-stone-600">
          The case is locked to keys. Yours is kept in this browser. Save your private link to open the case anywhere else: it is the only way back.
        </p>
        {own && (
          <button className="btn-ghost btn-sm mt-2" onClick={() => copy(caseLink(c.case_id, own), "owner")}>
            {copied === "owner" ? "Copied ✓" : "Copy my private link"}
          </button>
        )}
      </div>
      <form onSubmit={invite} className="space-y-2 border-t border-stone-100 pt-3">
        <label className="block text-sm font-medium" htmlFor="reviewer-name">Invite a reviewer</label>
        <p className="text-xs text-stone-500">They can read the case and answer questions, but not delete it. Each answer is recorded under their name.</p>
        <div className="flex gap-2">
          <input id="reviewer-name" className="input flex-1" placeholder="Their name, e.g. Priya (CA)" value={name} onChange={(e) => setName(e.target.value)} maxLength={60} />
          <button className="btn-primary" disabled={busy || !name.trim()}>{busy ? "Making…" : "Make link"}</button>
        </div>
      </form>
      {made && (
        <div className="rounded-lg bg-ledger-50 p-3 text-sm">
          <p>Link for <strong>{made.name}</strong>. Send it to them privately. It is shown only once.</p>
          <p className="num mt-1 break-all text-xs text-stone-600">{made.link}</p>
          <button className="btn-ghost btn-sm mt-2" onClick={() => copy(made.link, "reviewer")}>{copied === "reviewer" ? "Copied ✓" : "Copy link"}</button>
        </div>
      )}
      {c.reviewers && c.reviewers.length > 0 && (
        <ul className="divide-y divide-stone-100 text-sm">
          {c.reviewers.map((n) => (
            <li key={n} className="flex items-center justify-between py-1.5">
              <span>{n}</span>
              <button className="text-xs text-flag-700 hover:underline" onClick={() => remove(n)}>Remove access</button>
            </li>
          ))}
        </ul>
      )}
      {err && <p className="text-sm text-flag-700">{err}</p>}
    </section>
  );
}
