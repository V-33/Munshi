"""Deliverable agent: the files the owner receives. Figures come from the tax tool; text never adds numbers."""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from ..llm import LLMRequest, NotAvailable, get_router


def _w(path: Path, obj) -> str:
    path.write_text(json.dumps(obj, indent=2, default=str))
    return path.name


def pnl(case) -> list[tuple[str, Decimal]]:
    """Month P&L on taxable values (GST is not income or cost, except blocked credit, which is a cost)."""
    acc = defaultdict(Decimal)
    for rec in case.active():
        d = rec["doc"]
        taxable = sum((l.taxable_value for l in d.lines), Decimal(0))
        sign = -1 if rec["kind"].startswith("credit_note") else 1
        if rec["direction"] == "sales":
            acc["Sales"] += sign * taxable
        else:
            acc[rec["account"] or "Purchases"] += sign * taxable
    for ln in case.month["documents"]:
        for l in ln["lines"]:
            if l.get("itc_blocked"):
                acc["Staff welfare"] += Decimal(l["taxable_value"]) * Decimal(l["rate"]) / 100  # GST not creditable
    for t in case.bank:
        if not t.matched_docs and t.withdrawal and t.category not in ("Drawings", None):
            acc[t.category] += t.withdrawal
    income = acc.pop("Sales", Decimal(0))
    rows = [("Sales (net of returns)", income)]
    expenses = sorted(acc.items())
    rows += [(f"Less: {k}", -v.quantize(Decimal("0.01"))) for k, v in expenses]
    rows.append(("Profit before stock adjustment and depreciation", (income - sum(acc.values())).quantize(Decimal("0.01"))))
    return rows


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    """Every number in a text, with grouping commas removed (so 1,33,941.04 and 133,941.04 are the same)."""
    return {n.replace(",", "").rstrip(".") for n in _NUM.findall(text)}


def _same_numbers(original: str, rewrite: str) -> bool:
    """A rewrite may change words, never figures: it keeps every number and adds none.
    Anything else and the plain note, built from the tax tool's figures, is sent instead."""
    return _numbers(rewrite) == _numbers(original)


def owner_note(case) -> str:
    s = case.returns["summary"]
    g3 = case.returns["gstr3b"]
    resolved = [i for i in case.review.values() if i.status == "resolved" and i.type != "suspicious_instruction"]
    facts = {
        "business": case.business["name"], "period": case.business["period"],
        "cash_payable_total": s["cash_payable_total"], "cash_payable": s["cash_payable"],
        "itc_net": g3["itc_elg"]["itc_net"], "itc_deferred_total": s["itc_deferred_total"],
        "credit_carried_forward": s["credit_carried_forward"],
        "decisions": [{"question": i.question, "answer": i.answer} for i in resolved],
    }
    lines = [
        f"# {case.business['name']}: GST for {case.business['period']}",
        "",
        f"**You owe Rs {s['cash_payable_total']:,.2f} in GST this month** "
        f"(IGST {s['cash_payable']['igst']:,.2f}, CGST {s['cash_payable']['cgst']:,.2f}, SGST {s['cash_payable']['sgst']:,.2f}).",
        f"Input tax credit used: IGST {g3['itc_elg']['itc_net']['iamt']:,.2f}, CGST {g3['itc_elg']['itc_net']['camt']:,.2f}, "
        f"SGST {g3['itc_elg']['itc_net']['samt']:,.2f}.",
    ]
    if s["itc_deferred_total"]:
        lines.append(f"Rs {s['itc_deferred_total']:,.2f} of credit is waiting for your suppliers to file; it is not claimed yet.")
    carry = sum(s["credit_carried_forward"].values())
    if carry:
        lines.append(f"Rs {carry:,.2f} of unused credit carries forward to next month.")
    rows = pnl(case)
    sales, profit = rows[0][1], rows[-1][1]
    expenses = -sum((v for _, v in rows[1:-1]), Decimal(0))
    other = [r for r in rows[1:-1] if not r[0].startswith("Less: Purchases")]
    biggest = min(other, key=lambda r: r[1], default=None)  # expense rows are negative
    lines += ["", "## Your month in numbers",
              f"Sales Rs {sales:,.2f}, expenses Rs {expenses:,.2f}, so **profit Rs {profit:,.2f}** "
              "before stock changes and depreciation. These figures leave out GST you collect or claim back."]
    if biggest is not None and biggest[1]:
        lines.append(f"Apart from stock and purchases, your biggest cost was {biggest[0].removeprefix('Less: ').lower()} "
                     f"at Rs {-biggest[1]:,.2f}.")
    if resolved:
        lines += ["", "## Decisions made this month"]
        lines += [f"- {i.question} **{next(o.label for o in i.options if o.key == i.answer)}**" for i in resolved]
    lines += ["", "The GSTR-1 and GSTR-3B files are ready to upload. Please review them before filing; Munshi prepares "
              "returns and a human signs off, it does not file on your behalf."]
    text = "\n".join(lines)
    try:  # optional: a friendlier wording from the text model; the figures above stay as computed
        res = get_router().complete(LLMRequest(
            "owner_note", "Rewrite this note to a small-business owner in plain, warm English. Keep every number and "
            "every decision exactly as given. Return JSON {\"note\": markdown}.", text))
        note = res.data.get("note", "")
        if note and f"{s['cash_payable_total']:,.2f}" in note and _same_numbers(text, note):
            return note
    except NotAvailable:
        pass
    return text


def write(case, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    files["ledger"] = _w(out / "ledger.json", case.month)
    files["gstr1"] = _w(out / "gstr1.json", case.returns["gstr1"])
    files["gstr3b"] = _w(out / "gstr3b.json", case.returns["gstr3b"])
    files["summary"] = _w(out / "summary.json", case.returns["summary"])
    files["qa"] = _w(out / "qa.json", case.qa)
    files["review_log"] = _w(out / "review_log.json", [json.loads(i.model_dump_json()) for i in case.review.values()])
    with open(out / "ledger.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Doc", "Kind", "Party", "GSTIN", "POS", "HSN", "Rate", "Taxable", "Account", "In 2B", "Source"])
        acct = {r["key"]: r["account"] for r in case.active()}
        for d in case.month["documents"]:
            for l in d["lines"]:
                w.writerow([d["date"], d["number"], d["kind"], d["counterparty"]["name"], d["counterparty"]["gstin"] or "",
                            d["place_of_supply"], l["hsn"], l["rate"], l["taxable_value"], acct.get(d["doc_id"], ""),
                            d.get("in_gstr2b", ""), d["source"]["locator"]])
    files["ledger_csv"] = "ledger.csv"
    with open(out / "bank_reconciliation.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Narration", "Ref", "Withdrawal", "Deposit", "Category", "Matched documents", "Note"])
        for t in case.bank:
            w.writerow([t.date, t.narration, t.ref, t.withdrawal or "", t.deposit or "", t.category,
                        " ".join(t.matched_docs), t.match_note or ""])
    files["bank"] = "bank_reconciliation.csv"
    with open(out / "pnl.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Line", "Amount"])
        for k, v in pnl(case):
            w.writerow([k, f"{v:.2f}"])
    files["pnl"] = "pnl.csv"
    (out / "owner_note.md").write_text(owner_note(case))
    files["owner_note"] = "owner_note.md"
    return files
