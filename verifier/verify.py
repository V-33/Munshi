"""Independent verification of a Munshi filing. Needs no API key and never imports the pipeline.

    python -m verifier RUN_DIR/outputs --inputs CASE_DIR/inputs

Checks
  1. GSTR-1, GSTR-3B and the ledger match their JSON Schemas.
  2. Recomputing both returns from the approved ledger with the separate reference calculator gives the
     same figures (to the paisa).
  3. Every GSTIN is valid (check digit), and every invoice claiming credit carries a valid one.
  4. Every ledger document traces to an uploaded file whose SHA-256 matches.
  5. Credit is claimed only on documents present in the uploaded GSTR-2B, unless a reviewer approved it.
  6. GSTR-1 and GSTR-3B agree on taxable outward supplies.
  7. No document is counted twice (same party, same number).
  8. Every uploaded invoice is either in the ledger or was discarded by a recorded review decision.
  9. The reverse of 5: credit that GSTR-2B shows is claimed, unless a recorded review decision left it out.
     Without this, a wrong discard or a misread bill number loses real credit while every other check passes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import jsonschema

import refcalc
from refcalc.gstin import gstin_is_valid

from .project import diff, project

ROOT = Path(__file__).resolve().parents[1]


def _schema(name):
    return json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text())


def _deep_diff(a, b, path=""):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: present in only one")
            else:
                out += _deep_diff(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: {len(a)} vs {len(b)} entries")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += _deep_diff(x, y, f"{path}[{i}]")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > 0.005:
            out.append(f"{path}: {a} vs {b}")
    elif a != b:
        out.append(f"{path}: {a!r} vs {b!r}")
    return out


def verify(outputs: Path, inputs: Path) -> list[dict]:
    outputs, inputs = Path(outputs), Path(inputs)
    L = lambda n: json.loads((outputs / n).read_text())  # noqa: E731
    ledger, g1, g3, summ = L("ledger.json"), L("gstr1.json"), L("gstr3b.json"), L("summary.json")
    review = L("review_log.json") if (outputs / "review_log.json").exists() else []
    results = []

    def check(name, failures):
        results.append({"check": name, "passed": not failures, "details": failures[:10]})

    for name, doc in (("gstr1", g1), ("gstr3b", g3), ("month", ledger)):
        errs = list(jsonschema.Draft202012Validator(_schema(name)).iter_errors(doc))
        check(f"{name} matches its JSON Schema", [e.message for e in errs])

    ref = refcalc.compute(ledger)
    check("GSTR-3B recomputed by the reference calculator matches", _deep_diff(ref["gstr3b"], g3, "gstr3b"))
    check("GSTR-1 recomputed by the reference calculator matches", _deep_diff(ref["gstr1"], g1, "gstr1"))
    check("tax payable and credit carried forward match", [f"{k}: {e} vs {a}" for k, e, a in diff(
        project(ref["gstr1"], ref["gstr3b"], ref["summary"]), project(g1, g3, summ)) if k.startswith("sum.")])

    bad = []
    if not gstin_is_valid(ledger["business"]["gstin"]):
        bad.append(f"business GSTIN {ledger['business']['gstin']}")
    for e in g1["b2b"] + g1["cdnr"]:
        if not gstin_is_valid(e["ctin"]):
            bad.append(f"GSTR-1 recipient {e['ctin']}")
    for d in ledger["documents"]:
        if d.get("in_gstr2b") and not gstin_is_valid(d["counterparty"]["gstin"]):
            bad.append(f"{d['number']} claims credit with GSTIN {d['counterparty']['gstin']}")
    check("all GSTINs valid; credit only on valid GSTINs", bad)

    bad = []
    for d in ledger["documents"]:
        src = d.get("source", {})
        f = inputs / src.get("file", "")
        if not f.is_file():
            bad.append(f"{d['number']}: source file {src.get('file')} not found")
        elif src.get("sha256") and hashlib.sha256(f.read_bytes()).hexdigest() != src["sha256"]:
            bad.append(f"{d['number']}: {src['file']} changed since it was read")
    check("every ledger document traces to an uploaded file (hash checked)", bad)

    approved_claims = {r["id"].split(":", 1)[1] for r in review
                       if r["type"] in ("not_in_2b", "2b_value_mismatch") and r.get("answer") == "claim"}
    twob, twob_credit = set(), {}
    p2b = inputs / "gstr2b.json"
    if p2b.exists():
        dd = json.loads(p2b.read_text())["data"]["docdata"]
        twob = {(s["ctin"], i["inum"].upper()) for s in dd.get("b2b", []) for i in s["inv"]}
        twob |= {(s["ctin"], n["ntnum"].upper()) for s in dd.get("cdnr", []) for n in s["nt"]}
        for s in dd.get("b2b", []):
            for i in s["inv"]:
                tax = sum(it.get(k, 0) for it in i.get("items", i.get("itms", [])) for k in ("igst", "cgst", "sgst", "cess"))
                if i.get("itcavl", "Y") == "Y" and tax > 0:
                    twob_credit[(s["ctin"].upper(), i["inum"].strip().upper())] = (i["inum"].strip(), round(tax, 2))
    bad = [d["number"] for d in ledger["documents"]
           if d.get("in_gstr2b") and ((d["counterparty"]["gstin"] or ""), d["number"].upper()) not in twob
           and d["source"].get("locator", d["source"]["file"]) not in approved_claims]
    check("credit claimed only on documents in GSTR-2B (or approved by a reviewer)", bad)

    seen, bad = {}, []
    for d in ledger["documents"]:
        k = (d["kind"], (d["counterparty"]["gstin"] or d["counterparty"]["name"]).upper(), d["number"].upper())
        if k in seen and not d["source"].get("locator", "").startswith("sales_register"):
            bad.append(f"{d['number']} appears twice ({seen[k]} and {d['source']['file']})")
        seen.setdefault(k, d["source"]["file"])
    check("no document is counted twice", bad)

    tx1 = sum(i["itm_det"]["txval"] for e in g1["b2b"] for v in e["inv"] for i in v["itms"])
    tx1 += sum(i["itm_det"]["txval"] for e in g1["b2cl"] for v in e["inv"] for i in v["itms"])
    tx1 += sum(r["txval"] for r in g1["b2cs"])
    tx1 -= sum(i["itm_det"]["txval"] for e in g1["cdnr"] for n in e["nt"] for i in n["itms"])
    tx3 = g3["sup_details"]["osup_det"]["txval"]
    check("GSTR-1 and GSTR-3B agree on taxable outward supplies", [] if abs(tx1 - tx3) < 0.005 else [f"{tx1:.2f} vs {tx3:.2f}"])

    claimed = {((d["counterparty"]["gstin"] or "").upper(), d["number"].strip().upper()) for d in ledger["documents"]
               if d["kind"] == "purchase_invoice" and d.get("in_gstr2b")}
    by_file = {d["source"].get("locator", d["source"]["file"]): d for d in ledger["documents"]}
    left_out = set()
    for r in review:
        if r.get("status") != "resolved":
            continue
        ref = r["id"].split(":", 1)[1]
        if r["type"] == "unclaimed_2b_credit" and r.get("answer") == "leave":
            ctin, _, num = ref.partition("/")
            left_out.add((ctin.upper(), num.strip().upper()))
        elif (r["type"], r.get("answer")) in (("2b_value_mismatch", "defer"), ("invalid_gstin", "no_itc")) and ref in by_file:
            d = by_file[ref]
            left_out.add(((d["counterparty"]["gstin"] or "").upper(), d["number"].strip().upper()))
    check("credit shown in GSTR-2B is claimed, or a reviewer chose to leave it out",
          [f"{num}: Rs {tax:,.2f} not claimed" for k, (num, tax) in sorted(twob_credit.items())
           if k not in claimed and k not in left_out])

    in_ledger = {d["source"]["file"] for d in ledger["documents"]}
    decided = {r["id"].split(":", 1)[1] for r in review if r.get("answer") == "discard"}
    decided |= {ref for r in review if r.get("answer") == "discard" for ref in r.get("refs", [])[:1]}
    uploaded = sorted(p.relative_to(inputs).as_posix() for p in (inputs / "invoices").glob("*")) if (inputs / "invoices").exists() else []
    check("every uploaded invoice is in the ledger or was discarded by a reviewer",
          [u for u in uploaded if u not in in_ledger and u not in decided])
    return results


def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(prog="verifier")
    ap.add_argument("outputs")
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = verify(Path(a.outputs), Path(a.inputs))
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        for r in res:
            print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['check']}")
            for d in r["details"]:
                print(f"        {d}")
        print("\nVERIFIED" if all(r["passed"] for r in res) else "\nNOT VERIFIED")
    return 0 if all(r["passed"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
