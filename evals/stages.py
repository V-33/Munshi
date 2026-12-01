"""Per-stage evals: each agent is fed PERFECT inputs from the answer key, so a score below 100% is that
stage's own fault and not something it inherited from the stage before.

    python -m evals.stages --cases cases          (make eval-stages)

Stages
  extraction      invoice files -> fields                       (in the current model mode)
  categorisation  true documents -> accounts; bank lines -> accounts
  reconciliation  true documents + bank statement -> matches; true purchases + 2B -> in/out of 2B
  tax             true ledger -> returns, compared with the answer key
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

from munshi import tax
from munshi.agents import categorise, extraction, intake, reconcile
from munshi.models import ExtractedDoc
from verifier.project import diff, project


def truth_doc_to_extracted(d: dict, business: dict, payment_mode: str | None = None) -> ExtractedDoc:
    sales = d["kind"] in ("sales_invoice", "credit_note_issued")
    p = d["counterparty"]
    return ExtractedDoc.model_validate({
        "file": d["source"]["file"], "title": "credit_note" if d["kind"].startswith("credit_note") else "invoice",
        "number": d["number"], "date": d["date"],
        "seller_name": business["name"] if sales else p["name"], "seller_gstin": business["gstin"] if sales else p["gstin"],
        "buyer_name": p["name"] if sales else business["name"], "buyer_gstin": p["gstin"] if sales else business["gstin"],
        "place_of_supply": d["place_of_supply"], "original_number": d.get("original_number"),
        "lines": [{"description": l["description"], "hsn": l["hsn"], "qty": l["qty"], "uqc": l["uqc"],
                   "taxable_value": l["taxable_value"], "rate_printed": l["rate"]} for l in d["lines"]],
        "method": "truth", "payment_mode": payment_mode,
        "totals": {"total": d["source"].get("printed_total")}})


def _total(d: dict, business_state: str) -> Decimal:
    one = {"business": {"state_code": business_state, "gstin": "", "name": ""}, "period": "2026-11", "documents": [d]}
    return sum((Decimal(abs(l.taxable) + abs(l.tax)) / 100 for l in tax.explode(one)), Decimal(0))


def _load(case: Path):
    ak = case / "answer_key"
    month = json.loads((ak / "month.json").read_text())
    bank_truth = {r["ref"]: r for r in json.loads((ak / "bank.json").read_text())}
    return month, bank_truth


def stage_extraction(case: Path) -> Counter:
    month, _ = _load(case)
    c = Counter()
    for d in month["documents"]:
        f = d["source"]["file"]
        if not f.startswith("invoices/"):
            continue
        kind = "photo" if f.endswith((".jpg", ".png")) else "pdf"
        c[f"{kind}_docs"] += 1
        try:
            got = extraction.extract(case / "inputs" / f, f)
        except extraction.Unreadable:
            c[f"{kind}_unreadable"] += 1
            continue
        sales = d["kind"] in ("sales_invoice", "credit_note_issued")
        ok = {"number": got.number == d["number"], "date": got.date == d["date"],
              "gstin": (got.buyer_gstin if sales else got.seller_gstin) == d["counterparty"]["gstin"],
              "amounts": [f"{l.taxable_value:.2f}" for l in got.lines] == [l["taxable_value"] for l in d["lines"]],
              "hsn": [l.hsn for l in got.lines] == [l["hsn"] for l in d["lines"]]}
        for k, v in ok.items():
            c[f"{kind}_{k}_ok"] += v
        c[f"{kind}_read"] += 1
    return c


def stage_categorisation(case: Path) -> Counter:
    month, bank_truth = _load(case)
    c = Counter()
    want_by_doc = {n: r["category"] for r in bank_truth.values() for n in r["docs"]}
    for d in month["documents"]:
        if d["kind"] != "purchase_invoice" or d["number"] not in want_by_doc:
            continue
        got = categorise.doc_account(truth_doc_to_extracted(d, month["business"]), "purchase")
        c["doc_total"] += 1
        c["doc_ok"] += got == want_by_doc[d["number"]]
    bank = intake.load_bank(case / "inputs" / "bank_statement.csv")
    for t in bank:
        truth = bank_truth[t.ref]
        if truth["docs"]:
            continue  # lines with documents are categorised through their document
        acct, _, why = categorise.categorise_bank_line(t)
        c["bank_total"] += 1
        c["bank_ok"] += acct == truth["category"]
        # A large unexplained payment must end with a person unless a rule is sure.
        if t.withdrawal > 5000 and truth["category"] == "Purchases - no invoice":
            c["must_escalate"] += 1
            c["would_escalate"] += not why.startswith("rule:")
    return c


def stage_reconciliation(case: Path) -> Counter:
    month, bank_truth = _load(case)
    biz = month["business"]
    bank = intake.load_bank(case / "inputs" / "bank_statement.csv")
    mode = {}
    for r in bank_truth.values():
        for n in r["docs"]:
            nar = next(t.narration for t in bank if t.ref == r["ref"]).upper()
            mode[n] = "UPI" if "UPI SETTLEMENT" in nar else "CASH" if "CASH DEPOSIT" in nar else None
    recs = []
    for d in month["documents"]:
        m = mode.get(d["number"])
        if m == "CASH" and d["kind"] == "credit_note_issued":
            m = "REFUND"  # a counter return paid back from the till
        x = truth_doc_to_extracted(d, biz, m)
        account = "Sales" if d["kind"].startswith("sales") else categorise.doc_account(x, "purchase")
        recs.append({"doc": x, "kind": d["kind"], "total": _total(d, biz["state_code"]), "account": account,
                     "register": d["source"]["file"] == "sales_register.csv", "truth": d})
    reconcile.match_b2c_receipts(bank, [r for r in recs if r["register"]])
    reconcile.match_party_payments(bank, [r for r in recs if r["kind"] == "sales_invoice" and not r["register"]], "in")
    reconcile.match_party_payments(bank, [r for r in recs if r["kind"] == "purchase_invoice"], "out")
    c = Counter()
    bills = [r for r in recs if r["kind"] == "purchase_invoice"]
    for t in bank:
        want, have = set(bank_truth[t.ref]["docs"]), set(t.matched_docs)
        c["tp"] += bool(want) and have == want
        c["fp"] += bool(have) and have != want
        c["fn"] += bool(want) and have != want
        if want and not have:  # not matched on its own: would the pipeline put the right bill to a person?
            cands = reconcile.unpaid_with_amount(t, bills)
            c["fn_offered"] += [r["doc"].number for r in cands] == sorted(want)
    twob = intake.load_gstr2b(case / "inputs" / "gstr2b.json")
    purchases = [r for r in recs if r["kind"] in ("purchase_invoice", "credit_note_received")]
    reconcile.match_2b(purchases, twob)
    for r in purchases:
        c["2b_total"] += 1
        c["2b_ok"] += bool(r["in_2b"]) == bool(r["truth"].get("in_gstr2b"))
    return c


def stage_tax(case: Path) -> Counter:
    month, _ = _load(case)
    r = tax.compute_returns(month)
    expected = json.loads((case / "answer_key" / "expected.json").read_text())
    d = diff(expected, project(r["gstr1"], r["gstr3b"], r["summary"]))
    return Counter({"total": 1, "exact": int(not d)})


def run(cases: Path, stages=("extraction", "categorisation", "reconciliation", "tax")) -> dict:
    fns = {"extraction": stage_extraction, "categorisation": stage_categorisation,
           "reconciliation": stage_reconciliation, "tax": stage_tax}
    totals = {s: Counter() for s in stages}
    for case in sorted(p for p in Path(cases).iterdir() if (p / "answer_key").is_dir()):
        for s in stages:
            totals[s].update(fns[s](case))
    return {s: dict(c) for s, c in totals.items()}


def pct(a, b):
    return round(100 * a / b, 1) if b else None


def report(t: dict) -> str:
    rows = []
    if "extraction" in t:
        e = t["extraction"]
        for kind in ("pdf", "photo"):
            n, read = e.get(f"{kind}_docs", 0), e.get(f"{kind}_read", 0)
            fields = ", ".join(f"{k} {pct(e.get(f'{kind}_{k}_ok', 0), read)}%" for k in ("number", "date", "gstin", "amounts", "hsn"))
            rows.append((f"Extraction, {kind}s", f"read {read}/{n}; {fields}" if read else f"read 0/{n} (no model available)"))
    if "categorisation" in t:
        c = t["categorisation"]
        rows.append(("Categorisation, documents", f"{pct(c.get('doc_ok', 0), c.get('doc_total', 0))}% of {c.get('doc_total', 0)}"))
        rows.append(("Categorisation, bank lines without documents", f"{pct(c.get('bank_ok', 0), c.get('bank_total', 0))}% of {c.get('bank_total', 0)}"))
        rows.append(("Large unexplained payments sent to a person", f"{c.get('would_escalate', 0)}/{c.get('must_escalate', 0)}"))
    if "reconciliation" in t:
        r = t["reconciliation"]
        rows.append(("Bank matching precision / recall (automatic)",
                     f"{pct(r['tp'], r['tp'] + r['fp'])}% / {pct(r['tp'], r['tp'] + r['fn'])}%"))
        if r.get("fn"):
            rows.append(("Unmatched payments where the right bill is put to a person",
                         f"{r.get('fn_offered', 0)}/{r['fn']} (the payee was paid under another trade name)"))
        rows.append(("GSTR-2B matching", f"{pct(r['2b_ok'], r['2b_total'])}% of {r['2b_total']}"))
    if "tax" in t:
        rows.append(("Tax tool on the true ledger", f"{t['tax']['exact']}/{t['tax']['total']} exact"))
    return "\n".join(["| Stage (perfect inputs) | Result |", "|---|---|"] + [f"| {a} | {b} |" for a, b in rows]) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="evals.stages")
    ap.add_argument("--cases", default="cases")
    ap.add_argument("--stage", action="append", help="run only these stages")
    ap.add_argument("--results", default="evals/results")
    a = ap.parse_args(argv)
    t = run(Path(a.cases), tuple(a.stage) if a.stage else ("extraction", "categorisation", "reconciliation", "tax"))
    md = report(t)
    out = Path(a.results)
    out.mkdir(parents=True, exist_ok=True)
    (out / "stages.md").write_text("# Munshi per-stage eval\n\n" + md)
    (out / "stages.json").write_text(json.dumps(t, indent=2))
    print(md)


if __name__ == "__main__":
    main()
