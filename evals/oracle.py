"""An 'oracle reviewer' that answers review items the way a careful human would, using the answer key.

It stands in for the firm's reviewer during evals. Every answer it gives is counted as an escalation (a human
touch), so it can never make the pipeline look more automated than it is.
"""
import json
from pathlib import Path


class Oracle:
    def __init__(self, answer_key: Path):
        ak = Path(answer_key)
        self.month = json.loads((ak / "month.json").read_text())
        self.bank = {r["ref"]: r for r in json.loads((ak / "bank.json").read_text())}
        self.expected = json.loads((ak / "escalations.json").read_text())
        self.by_file = {d["source"]["file"]: d for d in self.month["documents"] if "file" in d["source"]}
        # a byte-identical copy of a true document is the same document (a human keying it would see that)
        inputs = ak.parent / "inputs"
        by_hash = {}
        for f, d in list(self.by_file.items()):
            if (inputs / f).is_file():
                by_hash[(inputs / f).read_bytes()] = d
        if (inputs / "invoices").is_dir():
            for p in (inputs / "invoices").iterdir():
                rel = f"invoices/{p.name}"
                if rel not in self.by_file and p.read_bytes() in by_hash:
                    self.by_file[rel] = by_hash[p.read_bytes()]
        self.asked = []

    def _payload(self, d):
        biz = self.month["business"]
        sales = d["kind"] in ("sales_invoice", "credit_note_issued")
        party = d["counterparty"]
        return {
            "title": "credit_note" if d["kind"].startswith("credit_note") else "invoice",
            "number": d["number"], "date": d["date"],
            "seller_name": biz["name"] if sales else party["name"], "seller_gstin": biz["gstin"] if sales else party["gstin"],
            "buyer_name": party["name"] if sales else biz["name"], "buyer_gstin": party["gstin"] if sales else biz["gstin"],
            "place_of_supply": d["place_of_supply"], "original_number": d.get("original_number"),
            "lines": [{"description": l["description"], "hsn": l["hsn"], "qty": l["qty"], "uqc": l["uqc"],
                       "taxable_value": l["taxable_value"], "rate_printed": l["rate"]} for l in d["lines"]],
        }

    def __call__(self, case, items):
        answers = []
        dup_refs = {e["ref"] for e in self.expected if e["type"] == "duplicate"}
        for it in items:
            self.asked.append({"id": it.id, "type": it.type, "ref": it.id.split(":", 1)[1]})
            ref = it.id.split(":", 1)[1]
            a, payload = it.suggested, None
            if it.type == "unreadable_document":
                d = self.by_file.get(ref)
                if d is None:
                    a = "discard"
                else:
                    a, payload = "manual", self._payload(d)
            elif it.type == "duplicate":
                a = "discard" if set(it.refs) & dup_refs else "keep"  # either file of a planted pair may be asked about
            elif it.type in ("not_in_2b", "2b_value_mismatch"):
                d = self.by_file.get(ref)
                a = "claim" if d and d.get("in_gstr2b") else "defer"
            elif it.type == "payment_without_invoice":
                cat = self.bank.get(ref, {}).get("category")
                a = "drawings" if cat == "Drawings" else "expense_no_itc"
            elif it.type == "invalid_gstin":
                a = "no_itc"
            elif it.type == "payment_name_mismatch":
                a = "match" if self.bank.get(ref, {}).get("docs") == [it.payload["doc"]] else "no"
            elif it.type == "wrong_period":
                a = "keep" if ref in self.by_file else "discard"
            answers.append({"id": it.id, "answer": a, "payload": payload, "by": "oracle"})
        return answers
