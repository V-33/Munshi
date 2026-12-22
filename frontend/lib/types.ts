export type Option = { key: string; label: string };

export type ReviewItem = {
  id: string;
  type: string;
  question: string;
  options: Option[];
  suggested: string;
  impact: number;
  confidence: number;
  refs: string[];
  blocking: boolean;
  status: "open" | "resolved" | "withdrawn";
  answer: string | null;
  answered_by: string | null;
  payload: Record<string, unknown> | null;
};

export type TimelineEvent = { state: string; at: number; note: string };

export type LlmCall = {
  task: string;
  provider: string;
  model: string;
  ok: boolean;
  cached: boolean;
  latency_ms?: number;
  fallback_from?: string | null;
  error?: string | null;
  at?: number;
};

export type Money3 = { igst: number; cgst: number; sgst: number };

export type Summary = {
  cash_payable_total: number;
  cash_payable: Money3;
  credit_carried_forward: Money3;
  itc_used?: Record<string, number>;
  itc_deferred_total: number;
  itc_deferred_docs?: string[];
};

export type Gstr3b = {
  sup_details: { osup_det: { txval: number; iamt: number; camt: number; samt: number } };
  itc_elg: { itc_net: { iamt: number; camt: number; samt: number } };
};

export type CaseStatus = "new" | "running" | "awaiting_review" | "qa_failed" | "done" | string;

export type CaseView = {
  case_id: string;
  status: CaseStatus;
  business: { name: string; gstin: string; period: string; state_code?: string; business_type?: string };
  timeline: TimelineEvent[];
  review: ReviewItem[];
  summary: Summary | null;
  gstr3b: Gstr3b | null;
  qa: { passed: boolean; failures: unknown[]; checks_passed: string[] } | null;
  outputs: Record<string, string>;
  llm_calls: LlmCall[];
  timings?: { seconds?: number };
  documents: number;
  bank_lines: number;
  bank_matched: number;
  files?: string[];
  /** set when a background run crashed */
  error?: string | null;
  documents_detail?: DocRow[];
  /** live API: who is looking, from the access key they sent */
  you?: { role: "owner" | "reviewer"; name: string };
  /** live API, owner only: names of the reviewers who hold a key */
  reviewers?: string[];
  /** live API: the owner key, only in the response that created the case */
  key?: string;
  /** live API: closed, nothing left open (warnings included) and the independent verifier passed */
  ready_to_file?: boolean;
  /** live API: what stands between a closed month and "ready to file" */
  not_ready?: string[];
  /** replay only: shown when the reviewer's choice differs from the recorded run */
  notice?: string;
};

export type DocRow = {
  key: string; status: string; kind: string | null; file: string | null; number: string | null; date: string | null;
  party: string | null; taxable: number | string | null; total: number | string | null; method: string | null; flags: string[];
  /** who confirmed a model's read: "pdf text", "GSTR-2B", a second model, or "unavailable" */
  second_read?: string | null;
};

export type VerifyResult = { verified: boolean; checks: { check: string; passed: boolean; details?: unknown[] }[] };

/** The invoice fields a reviewer keys in for a document Munshi could not read (backend ExtractedDoc). */
export type ManualLine = {
  description: string;
  hsn: string;
  qty: number;
  uqc?: string;
  taxable_value: string;
  rate_printed: string;
  tax_printed?: string | null;
};
export type ManualDoc = {
  title: "invoice" | "credit_note";
  number: string;
  date: string;
  seller_name: string;
  seller_gstin: string | null;
  buyer_name: string;
  buyer_gstin: string | null;
  place_of_supply: string | null;
  original_number?: string | null;
  lines: ManualLine[];
  totals?: { total?: string | null };
};
