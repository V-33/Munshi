"""Intake agent: classify what the customer uploaded, spot exact duplicates and missing documents."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from ..models import BankTxn, ExtractedDoc, ExtractedLine, PrintedTotals

INVOICE_EXT = {".pdf", ".jpg", ".jpeg", ".png"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify(inputs: Path) -> dict:
    """Return {"business": path, "bank": path, "register": path, "gstr2b": path, "invoices": [rel...], "unknown": [...]}"""
    found = {"business": None, "bank": None, "register": None, "gstr2b": None, "invoices": [], "unknown": []}
    for p in sorted(inputs.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(inputs).as_posix()
        ext = p.suffix.lower()
        if ext in INVOICE_EXT:
            found["invoices"].append(rel)
        elif ext == ".json":
            head = p.read_text()[:400]
            if '"docdata"' in head or '"rtnprd"' in head:
                found["gstr2b"] = rel
            elif '"gstin"' in head and '"period"' in head:
                found["business"] = rel
            else:
                found["unknown"].append(rel)
        elif ext == ".csv":
            header = p.read_text().splitlines()[0].lower() if p.stat().st_size else ""
            if "narration" in header or "withdrawal" in header:
                found["bank"] = rel
            elif "bill no" in header and "hsn" in header:
                found["register"] = rel
            else:
                found["unknown"].append(rel)
        else:
            found["unknown"].append(rel)
    # Likely copies ("... copy.pdf", "scan (1).jpg") sort last, so the original is the one that is read.
    found["invoices"].sort(key=lambda r: (any(m in r.lower() for m in ("copy", "(1)", "(2)", "dup")), r))
    return found


def exact_duplicates(inputs: Path, rels: list[str]) -> dict[str, str]:
    """Map duplicate file -> first file with identical bytes."""
    seen, dups = {}, {}
    for rel in rels:
        h = sha(inputs / rel)
        if h in seen:
            dups[rel] = seen[h]
        else:
            seen[h] = rel
    return dups


def load_bank(path: Path) -> list[BankTxn]:
    out = []
    with open(path, newline="") as f:
        for i, r in enumerate(csv.DictReader(f)):
            r = {k.strip().lower(): (v or "").strip() for k, v in r.items()}
            dt = datetime.strptime(r.get("txn date") or r.get("date"), "%d-%m-%Y").date().isoformat()
            out.append(BankTxn(ref=r.get("ref no") or f"row{i + 2}", date=dt, narration=r.get("narration", ""),
                               withdrawal=Decimal(r.get("withdrawal") or 0), deposit=Decimal(r.get("deposit") or 0),
                               balance=Decimal(r["balance"]) if r.get("balance") else None))
    return out


def load_register(path: Path, business: dict) -> list[ExtractedDoc]:
    """POS sales register -> one B2C sales document per bill (rows grouped by bill number)."""
    bills = defaultdict(list)
    with open(path, newline="") as f:
        for i, r in enumerate(csv.DictReader(f)):
            bills[r["Bill No"]].append((i + 2, r))
    docs = []
    for number, rows in bills.items():
        first = rows[0][1]
        dt = datetime.strptime(first["Date"], "%d/%m/%Y").date().isoformat()
        lines = [ExtractedLine(description=r["Item"], hsn=r["HSN"], qty=float(r["Qty"]), unit_price=Decimal(r["Unit Price"]),
                               taxable_value=Decimal(r["Taxable"]), rate_printed=r["GST %"],
                               tax_printed=Decimal(r["CGST"]) + Decimal(r["SGST"]) + Decimal(r["IGST"]))
                 for _, r in rows]
        against = (first.get("Against Bill") or "").strip()  # a counter return refunded against an earlier bill
        docs.append(ExtractedDoc(
            title="credit_note" if against else "invoice", original_number=against or None,
            file=f"{path.name}#rows={','.join(str(n) for n, _ in rows)}", number=number, date=dt,
            seller_name=business["name"], seller_gstin=business["gstin"], buyer_name="Walk-in customer",
            place_of_supply=first.get("Customer State") or business["state_code"], lines=lines,
            totals=PrintedTotals(total=Decimal(first["Bill Total"])), confidence=1.0, method="register",
            payment_mode=(first.get("Payment Mode") or "").upper() or None))
    return docs


def load_gstr2b(path: Path) -> dict:
    """{(ctin, doc number): {"val": float, "kind": "invoice"|"credit_note"}}"""
    data = json.loads(path.read_text())["data"]["docdata"]
    out = {}
    for s in data.get("b2b", []):
        for inv in s.get("inv", []):
            tax = sum(it.get(k, 0) for it in inv.get("items", inv.get("itms", [])) for k in ("igst", "cgst", "sgst", "cess"))
            out[(s["ctin"], inv["inum"].strip().upper())] = {"val": inv["val"], "kind": "invoice", "itcavl": inv.get("itcavl", "Y"),
                                                              "tax": round(tax, 2), "inum": inv["inum"].strip()}
    for s in data.get("cdnr", []):
        for nt in s.get("nt", []):
            out[(s["ctin"], nt["ntnum"].strip().upper())] = {"val": nt["val"], "kind": "credit_note", "itcavl": nt.get("itcavl", "Y")}
    return out
