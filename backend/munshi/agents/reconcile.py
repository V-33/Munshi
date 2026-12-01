"""Reconciliation agent: bank <-> invoices <-> GSTR-2B. Deterministic matching first; names are fuzzy-matched."""
from __future__ import annotations

import re
from collections import defaultdict
from decimal import Decimal
from itertools import combinations

from rapidfuzz import fuzz

NAME_THRESHOLD = 72


def _norm(s: str) -> str:
    s = s.upper().replace("&", "AND")
    s = re.sub(r"\b(PVT|PRIVATE|LTD|LIMITED|M/S)\b", " ", s)
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()


def party_from_narration(n: str) -> str:
    n = n.upper()
    for prefix in ("NEFT CR ", "NEFT DR ", "UPI DR ", "UPI CR ", "IMPS DR ", "IMPS CR ", "RTGS DR ", "RTGS CR "):
        if n.startswith(prefix):
            return n[len(prefix):]
    return n


def name_score(narration: str, name: str) -> float:
    a, b = _norm(party_from_narration(narration)), _norm(name)
    if not a or not b:
        return 0.0
    # narrations are truncated: compare against the same-length prefix of the name as well
    return max(fuzz.token_set_ratio(a, b), fuzz.ratio(a, b[: len(a)]), fuzz.partial_ratio(a, b))


def match_b2c_receipts(bank, sales_docs):
    """UPI settlements (one per day) and cash deposits (weekly) against POS bills by payment mode."""
    upi = defaultdict(list)
    cash = []
    for rec in sales_docs:
        d = rec["doc"]
        if d.payment_mode == "UPI":
            upi[int(d.date[8:10])].append(rec)
        elif d.payment_mode == "CASH":
            cash.append({**rec, "signed": rec["total"]})
        elif d.payment_mode == "REFUND":  # cash paid back from the till, so that week's deposit is smaller
            cash.append({**rec, "signed": -rec["total"]})
    used_cash = set()
    for t in bank:
        if t.matched_docs or t.deposit <= 0:
            continue
        m = re.search(r"UPI SETTLEMENT .* (\d{2})NOV", t.narration.upper())
        if m:
            bills = upi.get(int(m.group(1)), [])
            if bills and sum(b["total"] for b in bills) == t.deposit:
                t.matched_docs = [b["doc"].number for b in bills]
                t.category = "Sales receipts"
                t.match_note = f"UPI settlement of {len(bills)} bills dated {m.group(1)} Nov"
            continue
        if "CASH DEPOSIT" in t.narration.upper():
            pending = sorted((c for c in cash if c["doc"].number not in used_cash and c["doc"].date <= t.date),
                             key=lambda c: c["doc"].date)
            # weekly deposits: try the bills since the last deposit, i.e. the 7-day window ending on the deposit date
            day = int(t.date[8:10])
            window = [c for c in pending if day - 7 < int(c["doc"].date[8:10]) <= day]
            for group in (window, pending):
                if group and sum(c["signed"] for c in group) == t.deposit:
                    t.matched_docs = [c["doc"].number for c in group]
                    used_cash.update(t.matched_docs)
                    t.category = "Sales receipts"
                    t.match_note = f"cash deposit of {len(group)} bills"
                    break


def match_party_payments(bank, docs, direction):
    """Match NEFT/UPI receipts (direction='in') or payments ('out') to invoices: exact amount or a 2-3 part split."""
    side = "deposit" if direction == "in" else "withdrawal"
    open_docs = [r for r in docs if r["total"] > 0]
    # Earlier bills first among equal amounts, and the earliest payment on or after the bill date first, so two
    # bills of the same amount from one party each take their own payment.
    for rec in sorted(open_docs, key=lambda r: (-r["total"], r["doc"].date)):
        d = rec["doc"]
        name = d.buyer_name if direction == "in" else d.seller_name
        cands = sorted((t for t in bank if not t.matched_docs and getattr(t, side) > 0 and t.date >= d.date[:8] + "01"
                        and name_score(t.narration, name) >= NAME_THRESHOLD), key=lambda t: (t.date < d.date, t.date))
        # The party pays (or is paid) what the bill says, even when the bill's printed tax is wrong.
        amounts = [rec["total"]] + ([d.totals.total] if d.totals.total and d.totals.total != rec["total"] else [])
        hit, amt = None, None
        for amt in amounts:
            hit = next(([t] for t in cands if getattr(t, side) == amt), None)
            if hit is None:
                for k in (2, 3):
                    hit = next((list(c) for c in combinations(cands, k)
                                if sum(getattr(t, side) for t in c) == amt), None)
                    if hit:
                        break
            if hit:
                break
        if hit:
            for t in hit:
                t.matched_docs = [rec["doc"].number]
                t.category = rec["account"]
                t.match_note = f"{'part ' if len(hit) > 1 else ''}payment for {rec['doc'].number} ({len(hit)} parts)" \
                    if len(hit) > 1 else f"payment for {rec['doc'].number}"
            if amt != rec["total"]:
                for t in hit:
                    t.match_note += f" (the printed total {amt} was paid; the correct total is {rec['total']})"
            rec["paid_via"] = [t.ref for t in hit]


def unpaid_with_amount(bank_line, docs) -> list:
    """Purchases nobody has paid yet whose total (computed or printed) is exactly this payment: candidates for a
    payee whose bank name has nothing in common with the name on the bill."""
    amt = bank_line.withdrawal
    return [r for r in docs if not r.get("paid_via") and r["total"] > 0 and r["doc"].date <= bank_line.date
            and amt in (r["total"], r["doc"].totals.total)]


def match_2b(purchase_docs, gstr2b: dict) -> None:
    """Set rec['in_2b'] and rec['2b_note'] for each purchase invoice / credit note received."""
    for rec in purchase_docs:
        d = rec["doc"]
        key = ((d.seller_gstin or "").upper(), d.number.strip().upper())
        hit = gstr2b.get(key)
        if hit is None:
            rec["in_2b"], rec["2b_note"] = False, "not found in GSTR-2B"
        elif abs(Decimal(str(hit["val"])) - rec["total"]) > 1:
            rec["in_2b"], rec["2b_note"] = None, f"value in 2B {hit['val']} differs from invoice {rec['total']}"
        elif hit.get("itcavl", "Y") != "Y":
            rec["in_2b"], rec["2b_note"] = False, "2B marks ITC as not available"
        else:
            rec["in_2b"], rec["2b_note"] = True, "matched in GSTR-2B"
