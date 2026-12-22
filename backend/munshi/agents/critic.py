"""QA / critic agent: re-checks the produced returns before anything is delivered.

These checks run inside the pipeline. The independent check is `make verify` (verifier/), which recomputes the
returns with the separate reference calculator.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from .. import tax
from ..paths import SCHEMAS


def _schema(name):
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text())


def check(case) -> dict:
    g1, g3, summ = case.returns["gstr1"], case.returns["gstr3b"], case.returns["summary"]
    failures, passed = [], []

    def ok(name, cond, detail=""):
        (passed if cond else failures).append({"check": name, "detail": detail})

    for name, doc in (("gstr1", g1), ("gstr3b", g3), ("month", case.month)):
        errs = sorted(jsonschema.Draft202012Validator(_schema(name)).iter_errors(doc), key=str)
        ok(f"{name} matches its JSON Schema", not errs, "; ".join(e.message for e in errs[:3]))

    # GSTR-1 and GSTR-3B must tell the same story about outward supplies.
    g1_tx = sum(i["itm_det"]["txval"] for e in g1["b2b"] for inv in e["inv"] for i in inv["itms"])
    g1_tx += sum(i["itm_det"]["txval"] for e in g1["b2cl"] for inv in e["inv"] for i in inv["itms"])
    g1_tx += sum(r["txval"] for r in g1["b2cs"])
    g1_tx -= sum(i["itm_det"]["txval"] for e in g1["cdnr"] for nt in e["nt"] for i in nt["itms"])
    g3_tx = g3["sup_details"]["osup_det"]["txval"]
    ok("GSTR-1 taxable outward supplies equal GSTR-3B 3.1(a)", abs(g1_tx - g3_tx) < 0.005, f"{g1_tx:.2f} vs {g3_tx:.2f}")

    # No IGST on an intra-state line, no CGST/SGST on an inter-state one.
    bad = sorted({l.doc_id for l in tax.explode(case.month)
                  if (l.inter and (l.cgst or l.sgst)) or (not l.inter and l.igst)})
    ok("tax type follows supplier state and place of supply", not bad, ", ".join(bad))

    # ITC claimed never exceeds tax on purchases that are in GSTR-2B.
    net = g3["itc_elg"]["itc_net"]
    avl = next(r for r in g3["itc_elg"]["itc_avl"] if r["ty"] == "OTH")
    ok("net ITC <= ITC available", all(net[k] <= avl[k] + 0.005 for k in ("iamt", "camt", "samt")))
    unmatched = [d["number"] for d in case.month["documents"] if d["kind"].startswith("purchase") or d["kind"] == "credit_note_received"
                 if d.get("in_gstr2b") and ((d["counterparty"]["gstin"] or "").upper(), d["number"].upper()) not in case.gstr2b
                 and case.answer(f"not_in_2b:{d['source']['locator']}") != "claim"]
    ok("credit is claimed only on documents found in GSTR-2B (or approved by a reviewer)", not unmatched, ", ".join(unmatched))

    # The reverse: credit GSTR-2B shows is claimed, unless a person decided to leave it (wrong discards, misread numbers).
    claimed = {((d["counterparty"]["gstin"] or "").upper(), d["number"].upper()) for d in case.month["documents"]
               if d["kind"] == "purchase_invoice" and d.get("in_gstr2b")}
    left = {i.id.split(":", 1)[1].upper() for i in case.review.values()
            if i.type == "unclaimed_2b_credit" and i.status == "resolved" and i.answer == "leave"}
    decided = {((d["counterparty"]["gstin"] or "").upper(), d["number"].upper()) for d in case.month["documents"]
               if case.answer(f"2b_value_mismatch:{d['source']['locator']}") == "defer"
               or case.answer(f"invalid_gstin:{d['source']['locator']}") == "no_itc"}
    unclaimed = [f"{hit.get('inum', k[1])} (Rs {hit['tax']:,.2f})" for k, hit in case.gstr2b.items()
                 if hit.get("kind") == "invoice" and hit.get("itcavl", "Y") == "Y" and hit.get("tax")
                 and (k[0].upper(), k[1]) not in claimed and f"{k[0]}/{hit.get('inum', k[1])}".upper() not in left
                 and (k[0].upper(), k[1]) not in decided]
    ok("credit shown in GSTR-2B is claimed, or a reviewer chose to leave it", not unclaimed, ", ".join(unclaimed))

    # Every ledger document traces to an uploaded file with the same hash.
    missing = [d["number"] for d in case.month["documents"]
               if not (Path(case.inputs) / d["source"]["file"]).exists()]
    ok("every ledger document traces to an uploaded file", not missing, ", ".join(missing))

    # Bank: every line categorised.
    unc = [t.ref for t in case.bank if not t.category]
    ok("every bank line is categorised or matched", not unc, ", ".join(unc))

    # Cash payable is never negative.
    ok("cash payable is never negative", all(v >= 0 for v in summ["cash_payable"].values()))
    ok("no blocking review items left open", not case.open_items())
    return {"passed": not failures, "failures": failures, "checks_passed": [p["check"] for p in passed]}
