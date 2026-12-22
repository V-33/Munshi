import type { CaseView, TimelineEvent } from "./types";

export type StepKey = "intake" | "extract" | "categorise" | "reconcile" | "review" | "tax" | "qa" | "deliver";

export const STEPS: { key: StepKey; agent: string; short?: string; does: string }[] = [
  { key: "intake", agent: "Intake", does: "Sorts the uploads, finds copies and missing documents" },
  { key: "extract", agent: "Extraction", does: "Reads every invoice: PDF text, or a vision model for photos" },
  { key: "categorise", agent: "Categorisation", short: "Categorise", does: "Books each bill to an account; rates come from the CBIC table" },
  { key: "reconcile", agent: "Reconciliation", short: "Reconcile", does: "Matches the bank to invoices, and purchases to GSTR-2B" },
  { key: "review", agent: "Human review", short: "Review", does: "A person decides only the items flagged for judgment" },
  { key: "tax", agent: "Tax engine", does: "Computes GSTR-1, GSTR-3B and set-off in plain code, no model" },
  { key: "qa", agent: "QA critic", does: "Re-checks schemas, totals and every invariant" },
  { key: "deliver", agent: "Deliverables", short: "Deliver", does: "Writes the returns, ledger, P&L and a note to the owner" },
];

export const stepOf = (state: string) => STEPS.find((s) => s.key === state);

export type StepState = "done" | "active" | "waiting" | "todo" | "failed";

/** Where each pipeline step stands, from the case history and status. */
export function stepStates(c: CaseView, events: TimelineEvent[], running: boolean): Record<StepKey, StepState> {
  const seen = new Set(events.map((e) => e.state));
  const answered = c.review.some((i) => i.status === "resolved");
  const awaiting = !running && c.status === "awaiting_review";
  const out = {} as Record<StepKey, StepState>;
  let activeSet = false;
  for (const s of STEPS) {
    let st: StepState;
    if (s.key === "review") {
      st = awaiting ? "waiting" : seen.has("tax") || answered ? "done" : "todo";
    } else if (seen.has(s.key)) {
      st = "done";
    } else {
      st = "todo";
    }
    if (s.key === "qa" && seen.has("qa") && !running && c.status === "qa_failed") st = "failed";
    if (st === "todo" && !activeSet && (running || c.status === "running") && !awaiting) {
      st = "active";
      activeSet = true;
    }
    out[s.key] = st;
  }
  return out;
}

export const ITEM_LABEL: Record<string, string> = {
  unreadable_document: "Could not read",
  duplicate: "Possible duplicate",
  invalid_gstin: "Invalid GSTIN",
  payment_without_invoice: "Payment with no bill",
  not_in_2b: "Missing from GSTR-2B",
  "2b_value_mismatch": "Differs from GSTR-2B",
  rate_mismatch: "Rate differs from schedule",
  tax_mismatch: "Printed tax is off",
  unknown_hsn: "HSN outside rate table",
  wrong_period: "Outside this month",
  suspicious_instruction: "Text aimed at software",
  missing_document: "Missing document",
  liability_swing: "Big change vs last month",
  payment_name_mismatch: "Payee name differs",
  unclaimed_2b_credit: "Credit in 2B not claimed",
  unconfirmed_read: "Figures read once",
};

export const itemLabel = (t: string) => ITEM_LABEL[t] ?? t.replace(/_/g, " ");

/** Review refs are input files ("invoices/x.jpg") or bank references ("U123..."). */
export const isFileRef = (ref: string) => /\.(pdf|jpe?g|png|webp|csv|json)$/i.test(ref);
