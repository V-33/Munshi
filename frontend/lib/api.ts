export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type Option = { key: string; label: string };
export type ReviewItem = {
  id: string; type: string; question: string; options: Option[]; suggested: string;
  impact: number; confidence: number; refs: string[]; blocking: boolean;
  status: "open" | "resolved"; answer: string | null; answered_by: string | null;
};
export type CaseView = {
  case_id: string; status: string; business: { name: string; gstin: string; period: string };
  timeline: { state: string; at: number; note: string }[]; review: ReviewItem[];
  summary: null | { cash_payable_total: number; cash_payable: Record<string, number>;
    credit_carried_forward: Record<string, number>; itc_deferred_total: number };
  outputs: Record<string, string>; documents: number; bank_lines: number; bank_matched: number;
  llm_calls: { task: string; provider: string; model: string; ok: boolean; cached: boolean }[];
};

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}${path}`, { cache: "no-store", ...init });
  if (!r.ok) throw new Error((await r.text()) || r.statusText);
  return r.json();
}

export const rupees = (n: number) =>
  "Rs " + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
