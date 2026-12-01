"""Reference returns calculator (Decimal arithmetic). See docs/gst-rules.md.

Input: a month dict in the canonical ledger format. Output: GSTR-1 dict, GSTR-3B dict and a summary.
"""
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .gstin import gstin_is_valid

PAISA = Decimal("0.01")
ZERO = Decimal("0")
B2CL_LIMIT = Decimal("100000")
SALES_KINDS = {"sales_invoice", "credit_note_issued"}
PURCHASE_KINDS = {"purchase_invoice", "credit_note_received"}


def _r(x: Decimal) -> Decimal:
    return x.quantize(PAISA, rounding=ROUND_HALF_UP)


def _num(x: Decimal) -> float:
    return float(_r(x))


class OutOfScope(Exception):
    pass


class _Line:
    """One invoice line with its computed tax, sign applied (credit notes are negative)."""

    def __init__(self, doc, line, business_state):
        self.doc = doc
        self.hsn = str(line["hsn"])
        self.desc = line.get("description", "")
        self.uqc = line.get("uqc", "OTH")
        self.qty = Decimal(str(line.get("qty", 0)))
        self.rate_raw = str(line["rate"])
        self.non_gst = self.rate_raw.upper() == "NONGST"
        self.rate = ZERO if self.non_gst else Decimal(self.rate_raw)
        self.blocked = bool(line.get("itc_blocked", False))
        sign = Decimal(-1) if doc["kind"].startswith("credit_note") else Decimal(1)
        taxable = Decimal(str(line["taxable_value"]))
        if doc["kind"] in SALES_KINDS:
            supplier_state = business_state
        else:
            supplier_state = doc["counterparty"]["state_code"]
        self.pos = doc["place_of_supply"]
        self.inter = supplier_state != self.pos
        if self.inter:
            i, c, s = _r(taxable * self.rate / 100), ZERO, ZERO
        else:
            i, c, s = ZERO, _r(taxable * self.rate / 200), _r(taxable * self.rate / 200)
        self.txval, self.iamt, self.camt, self.samt = (sign * v for v in (taxable, i, c, s))
        self.qty = sign * self.qty

    @property
    def tax(self):
        return self.iamt + self.camt + self.samt


def _lines(month):
    state = month["business"]["state_code"]
    out = []
    for doc in month["documents"]:
        for ln in doc["lines"]:
            out.append(_Line(doc, ln, state))
    return out


def _doc_value(doc_lines):
    return sum((abs(l.txval) + abs(l.tax) for l in doc_lines), ZERO)


def _registered(doc):
    g = doc["counterparty"].get("gstin")
    return bool(g)


def _claimable(doc):
    return doc.get("in_gstr2b", False) and gstin_is_valid(doc["counterparty"].get("gstin"))


def _amounts(lines):
    return {
        "txval": sum((l.txval for l in lines), ZERO),
        "iamt": sum((l.iamt for l in lines), ZERO),
        "camt": sum((l.camt for l in lines), ZERO),
        "samt": sum((l.samt for l in lines), ZERO),
    }


def _tax_block(a, with_txval=True):
    d = {"iamt": _num(a["iamt"]), "camt": _num(a["camt"]), "samt": _num(a["samt"]), "csamt": 0.0}
    if with_txval:
        d = {"txval": _num(a["txval"]), **d}
    return d


def _ret_period(month):
    y, m = month["period"].split("-")
    return f"{int(m):02d}{y}"


def _ddmmyyyy(iso):
    return date.fromisoformat(iso).strftime("%d-%m-%Y")


def gstr3b(month):
    lines = _lines(month)
    sales = [l for l in lines if l.doc["kind"] in SALES_KINDS]
    buys = [l for l in lines if l.doc["kind"] in PURCHASE_KINDS]

    taxable_out = [l for l in sales if not l.non_gst and l.rate > 0]
    nil_out = [l for l in sales if not l.non_gst and l.rate == 0]
    nongst_out = [l for l in sales if l.non_gst]

    unreg = defaultdict(list)
    for l in taxable_out:
        if l.inter and not _registered(l.doc):
            unreg[l.pos].append(l)

    itc_lines = [l for l in buys if not l.non_gst and l.rate > 0 and _claimable(l.doc)]
    avl = _amounts(itc_lines)
    rev = _amounts([l for l in itc_lines if l.blocked])
    net = {k: avl[k] - rev[k] for k in ("iamt", "camt", "samt")}

    def _inward(rows):
        inter = sum((l.txval for l in rows if l.inter), ZERO)
        intra = sum((l.txval for l in rows if not l.inter), ZERO)
        return _num(inter), _num(intra)

    gi, ga = _inward([l for l in buys if not l.non_gst and l.rate == 0])
    ni, na = _inward([l for l in buys if l.non_gst])
    zero_tax = {"iamt": 0.0, "camt": 0.0, "samt": 0.0, "csamt": 0.0}

    return {
        "gstin": month["business"]["gstin"],
        "ret_period": _ret_period(month),
        "sup_details": {
            "osup_det": _tax_block(_amounts(taxable_out)),
            "osup_zero": {"txval": 0.0, "iamt": 0.0, "csamt": 0.0},
            "osup_nil_exmp": {"txval": _num(_amounts(nil_out)["txval"])},
            "isup_rev": {"txval": 0.0, **zero_tax},
            "osup_nongst": {"txval": _num(_amounts(nongst_out)["txval"])},
        },
        "inter_sup": {
            "unreg_details": [
                {"pos": pos, "txval": _num(_amounts(ls)["txval"]), "iamt": _num(_amounts(ls)["iamt"])}
                for pos, ls in sorted(unreg.items())
            ],
            "comp_details": [],
            "uin_details": [],
        },
        "itc_elg": {
            "itc_avl": [
                {"ty": "IMPG", **zero_tax},
                {"ty": "IMPS", **zero_tax},
                {"ty": "ISRC", **zero_tax},
                {"ty": "ISD", **zero_tax},
                {"ty": "OTH", **_tax_block(avl, with_txval=False)},
            ],
            "itc_rev": [
                {"ty": "RUL", **_tax_block(rev, with_txval=False)},
                {"ty": "OTH", **zero_tax},
            ],
            "itc_net": _tax_block(net, with_txval=False),
            "itc_inelg": [{"ty": "RUL", **zero_tax}, {"ty": "OTH", **zero_tax}],
        },
        "inward_sup": {
            "isup_details": [
                {"ty": "GST", "inter": gi, "intra": ga},
                {"ty": "NONGST", "inter": ni, "intra": na},
            ]
        },
    }


def _items(doc_lines):
    by_rate = defaultdict(list)
    for l in doc_lines:
        if not l.non_gst and l.rate > 0:
            by_rate[l.rate].append(l)
    out = []
    for n, (rate, ls) in enumerate(sorted(by_rate.items()), start=1):
        a = _amounts(ls)
        det = {"rt": float(rate), "txval": _num(abs(a["txval"])), "iamt": _num(abs(a["iamt"])),
               "camt": _num(abs(a["camt"])), "samt": _num(abs(a["samt"])), "csamt": 0.0}
        out.append({"num": n, "itm_det": det})
    return out


def gstr1(month):
    lines = _lines(month)
    sales = [l for l in lines if l.doc["kind"] in SALES_KINDS]
    by_doc = defaultdict(list)
    for l in sales:
        by_doc[l.doc["doc_id"]].append(l)
    docs = {l.doc["doc_id"]: l.doc for l in sales}

    b2b, b2cl, cdnr = defaultdict(list), defaultdict(list), defaultdict(list)
    b2cs = defaultdict(list)
    nil = defaultdict(lambda: [ZERO, ZERO, ZERO])  # nil, exempt, non-gst
    hsn = {"B2B": defaultdict(list), "B2C": defaultdict(list)}

    for doc_id, dls in sorted(by_doc.items()):
        doc = docs[doc_id]
        reg = _registered(doc)
        inter = dls[0].inter
        val = _num(_doc_value(dls))
        items = _items(dls)
        for l in dls:
            hsn["B2B" if reg else "B2C"][(l.hsn, l.rate)].append(l)
            if l.non_gst or l.rate == 0:
                key = ("INTRB2B" if inter else "INTRAB2B") if reg else ("INTRB2C" if inter else "INTRAB2C")
                nil[key][2 if l.non_gst else 1] += l.txval
        if doc["kind"] == "sales_invoice":
            if reg:
                if items:
                    b2b[doc["counterparty"]["gstin"]].append({
                        "inum": doc["number"], "idt": _ddmmyyyy(doc["date"]), "val": val,
                        "pos": doc["place_of_supply"], "rchrg": "N", "inv_typ": "R", "itms": items})
            elif inter and _doc_value(dls) > B2CL_LIMIT:
                if items:
                    b2cl[doc["place_of_supply"]].append({
                        "inum": doc["number"], "idt": _ddmmyyyy(doc["date"]), "val": val, "itms": items})
            else:
                for l in dls:
                    if not l.non_gst and l.rate > 0:
                        b2cs[("INTER" if l.inter else "INTRA", l.pos, l.rate)].append(l)
        else:  # credit_note_issued
            if reg:
                if items:
                    cdnr[doc["counterparty"]["gstin"]].append({
                        "ntty": "C", "nt_num": doc["number"], "nt_dt": _ddmmyyyy(doc["date"]), "val": val,
                        "pos": doc["place_of_supply"], "rchrg": "N", "inv_typ": "R", "itms": items})
            else:
                orig = doc.get("original_number")
                orig_doc = next((d for d in month["documents"] if d["number"] == orig
                                 and d["kind"] == "sales_invoice"), None)
                if inter and orig_doc is not None and _doc_value(by_doc[orig_doc["doc_id"]]) > B2CL_LIMIT:
                    raise OutOfScope(f"credit note {doc['number']} is against a B2CL invoice (cdnur)")
                for l in dls:
                    if not l.non_gst and l.rate > 0:
                        b2cs[("INTER" if l.inter else "INTRA", l.pos, l.rate)].append(l)

    def _hsn_rows(groups):
        rows = []
        for n, ((code, rate), ls) in enumerate(sorted(groups.items()), start=1):
            a = _amounts(ls)
            rows.append({"num": n, "hsn_sc": code, "desc": ls[0].desc[:30], "uqc": ls[0].uqc,
                         "qty": float(sum((l.qty for l in ls), ZERO)), "rt": float(rate),
                         **_tax_block(a)})
        return rows

    out = {
        "gstin": month["business"]["gstin"],
        "fp": _ret_period(month),
        "b2b": [{"ctin": ctin, "inv": sorted(invs, key=lambda i: i["inum"])} for ctin, invs in sorted(b2b.items())],
        "b2cl": [{"pos": pos, "inv": sorted(invs, key=lambda i: i["inum"])} for pos, invs in sorted(b2cl.items())],
        "b2cs": [{"sply_ty": ty, "pos": pos, "typ": "OE", "rt": float(rate), **_tax_block(_amounts(ls))}
                 for (ty, pos, rate), ls in sorted(b2cs.items())],
        "cdnr": [{"ctin": ctin, "nt": sorted(nts, key=lambda n: n["nt_num"])} for ctin, nts in sorted(cdnr.items())],
        "nil": {"inv": [{"sply_ty": k, "nil_amt": _num(v[0]), "expt_amt": _num(v[1]), "ngsup_amt": _num(v[2])}
                        for k, v in sorted(nil.items())]},
        "hsn": {"hsn_b2b": _hsn_rows(hsn["B2B"]), "hsn_b2c": _hsn_rows(hsn["B2C"])},
    }
    return out


def _setoff(liab, cred):
    """Set-off per docs/gst-rules.md. liab and cred are dicts igst/cgst/sgst of Decimal."""
    L = dict(liab)
    C = dict(cred)
    used = defaultdict(lambda: ZERO)

    def use(credit_head, liab_head):
        amt = min(C[credit_head], L[liab_head])
        if amt > 0:
            C[credit_head] -= amt
            L[liab_head] -= amt
            used[f"{credit_head}->{liab_head}"] += amt

    use("igst", "igst")
    # Leave room for CGST/SGST's own credit, so none of it is stranded, then use up IGST credit (rule 88A).
    for head in ("cgst", "sgst"):
        room = max(ZERO, L[head] - C[head])
        amt = min(C["igst"], room)
        if amt > 0:
            C["igst"] -= amt
            L[head] -= amt
            used[f"igst->{head}"] += amt
    use("igst", "cgst")
    use("igst", "sgst")
    for target in ("cgst", "igst"):
        use("cgst", target)
    for target in ("sgst", "igst"):
        use("sgst", target)
    return L, C, used


def summary(month):
    g3 = gstr3b(month)
    o = g3["sup_details"]["osup_det"]
    n = g3["itc_elg"]["itc_net"]
    liab = {"igst": Decimal(str(o["iamt"])), "cgst": Decimal(str(o["camt"])), "sgst": Decimal(str(o["samt"]))}
    cred = {"igst": Decimal(str(n["iamt"])), "cgst": Decimal(str(n["camt"])), "sgst": Decimal(str(n["samt"]))}
    # A net negative liability (more credit notes than sales) is carried as extra credit, not a refund.
    for h in ("igst", "cgst", "sgst"):
        if liab[h] < 0:
            cred[h] -= liab[h]
            liab[h] = ZERO
        if cred[h] < 0:
            liab[h] -= cred[h]
            cred[h] = ZERO
    cash, carry, used = _setoff(liab, cred)

    deferred = ZERO
    deferred_docs = []
    for doc in month["documents"]:
        if doc["kind"] == "purchase_invoice" and not _claimable(doc):
            tax = sum((l.tax for l in _lines({"business": month["business"], "documents": [doc]})
                       if not l.non_gst), ZERO)
            if tax:
                deferred += tax
                deferred_docs.append(doc["doc_id"])
    return {
        "cash_payable": {h: _num(v) for h, v in cash.items()},
        "cash_payable_total": _num(sum(cash.values(), ZERO)),
        "credit_carried_forward": {h: _num(v) for h, v in carry.items()},
        "itc_used": {k: _num(v) for k, v in sorted(used.items())},
        "itc_deferred_total": _num(deferred),
        "itc_deferred_docs": sorted(deferred_docs),
    }


def compute(month):
    return {"gstr1": gstr1(month), "gstr3b": gstr3b(month), "summary": summary(month)}
