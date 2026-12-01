"""The pipeline's tax tool: pure code, integer paise, no LLM. Implements docs/gst-rules.md.

This is deliberately a separate implementation from refcalc/ (which uses Decimal). It must not import refcalc.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction

from . import gstin as gstin_mod

B2CL_LIMIT_PAISE = 100_000_00
HEADS = ("igst", "cgst", "sgst")


def to_paise(amount) -> int:
    s = str(amount).strip()
    neg = s.startswith("-")
    s = s.lstrip("-")
    rupees, _, paise = s.partition(".")
    paise = (paise + "00")[:2]
    v = int(rupees or 0) * 100 + int(paise)
    return -v if neg else v


def rupees(p: int) -> float:
    return round(p / 100, 2)


def round_half_away(x: Fraction) -> int:
    n = abs(x)
    q, r = divmod(n.numerator, n.denominator)
    if 2 * r >= n.denominator:
        q += 1
    return q if x >= 0 else -q


@dataclass
class TaxLine:
    doc_id: str
    kind: str
    hsn: str
    description: str
    uqc: str
    qty: Fraction
    rate: Fraction | None  # None for non-GST
    taxable: int  # signed paise
    igst: int
    cgst: int
    sgst: int
    inter: bool
    pos: str
    registered: bool
    claimable: bool
    blocked: bool

    @property
    def tax(self) -> int:
        return self.igst + self.cgst + self.sgst

    @property
    def taxable_rated(self) -> bool:
        return self.rate is not None and self.rate > 0


def line_tax(taxable_paise: int, rate: Fraction, inter: bool) -> tuple[int, int, int]:
    if inter:
        return round_half_away(taxable_paise * rate / 100), 0, 0
    half = round_half_away(taxable_paise * rate / 200)
    return 0, half, half


def explode(month: dict) -> list[TaxLine]:
    biz_state = month["business"]["state_code"]
    out = []
    for d in month["documents"]:
        outward = d["kind"] in ("sales_invoice", "credit_note_issued")
        sign = -1 if d["kind"].startswith("credit_note") else 1
        supplier_state = biz_state if outward else d["counterparty"]["state_code"]
        inter = supplier_state != d["place_of_supply"]
        party_gstin = d["counterparty"].get("gstin")
        claimable = (not outward) and bool(d.get("in_gstr2b")) and gstin_mod.is_valid(party_gstin)
        for ln in d["lines"]:
            rate = None if str(ln["rate"]).upper() == "NONGST" else Fraction(str(ln["rate"]))
            base = to_paise(ln["taxable_value"])
            i, c, s = line_tax(base, rate, inter) if rate else (0, 0, 0)
            out.append(TaxLine(
                doc_id=d["doc_id"], kind=d["kind"], hsn=str(ln["hsn"]), description=ln.get("description", ""),
                uqc=ln.get("uqc", "OTH"), qty=sign * Fraction(str(ln.get("qty", 0))), rate=rate,
                taxable=sign * base, igst=sign * i, cgst=sign * c, sgst=sign * s, inter=inter,
                pos=d["place_of_supply"], registered=bool(party_gstin), claimable=claimable,
                blocked=bool(ln.get("itc_blocked"))))
    return out


@dataclass
class Totals:
    txval: int = 0
    igst: int = 0
    cgst: int = 0
    sgst: int = 0

    def add(self, l: TaxLine):
        self.txval += l.taxable
        self.igst += l.igst
        self.cgst += l.cgst
        self.sgst += l.sgst
        return self

    def tax_json(self, txval=True):
        d = {"iamt": rupees(self.igst), "camt": rupees(self.cgst), "samt": rupees(self.sgst), "csamt": 0.0}
        return {"txval": rupees(self.txval), **d} if txval else d


def _tot(lines) -> Totals:
    t = Totals()
    for l in lines:
        t.add(l)
    return t


def _period(month):
    y, m = month["period"].split("-")
    return m.zfill(2) + y


def build_gstr3b(month: dict) -> dict:
    lines = explode(month)
    out_lines = [l for l in lines if l.kind in ("sales_invoice", "credit_note_issued")]
    in_lines = [l for l in lines if l.kind in ("purchase_invoice", "credit_note_received")]
    osup = _tot(l for l in out_lines if l.taxable_rated)
    nil = sum(l.taxable for l in out_lines if l.rate == 0)
    nongst = sum(l.taxable for l in out_lines if l.rate is None)
    unreg: dict[str, Totals] = {}
    for l in out_lines:
        if l.taxable_rated and l.inter and not l.registered:
            unreg.setdefault(l.pos, Totals()).add(l)
    avl = _tot(l for l in in_lines if l.taxable_rated and l.claimable)
    rev = _tot(l for l in in_lines if l.taxable_rated and l.claimable and l.blocked)
    net = Totals(0, avl.igst - rev.igst, avl.cgst - rev.cgst, avl.sgst - rev.sgst)
    z = {"iamt": 0.0, "camt": 0.0, "samt": 0.0, "csamt": 0.0}

    def split(sel):
        rows = [l for l in in_lines if sel(l)]
        return rupees(sum(l.taxable for l in rows if l.inter)), rupees(sum(l.taxable for l in rows if not l.inter))

    gi, ga = split(lambda l: l.rate == 0)
    ni, na = split(lambda l: l.rate is None)
    return {
        "gstin": month["business"]["gstin"],
        "ret_period": _period(month),
        "sup_details": {
            "osup_det": osup.tax_json(),
            "osup_zero": {"txval": 0.0, "iamt": 0.0, "csamt": 0.0},
            "osup_nil_exmp": {"txval": rupees(nil)},
            "isup_rev": {"txval": 0.0, **z},
            "osup_nongst": {"txval": rupees(nongst)},
        },
        "inter_sup": {
            "unreg_details": [{"pos": p, "txval": rupees(t.txval), "iamt": rupees(t.igst)} for p, t in sorted(unreg.items())],
            "comp_details": [],
            "uin_details": [],
        },
        "itc_elg": {
            "itc_avl": [{"ty": t, **z} for t in ("IMPG", "IMPS", "ISRC", "ISD")] + [{"ty": "OTH", **avl.tax_json(False)}],
            "itc_rev": [{"ty": "RUL", **rev.tax_json(False)}, {"ty": "OTH", **z}],
            "itc_net": net.tax_json(False),
            "itc_inelg": [{"ty": "RUL", **z}, {"ty": "OTH", **z}],
        },
        "inward_sup": {"isup_details": [{"ty": "GST", "inter": gi, "intra": ga}, {"ty": "NONGST", "inter": ni, "intra": na}]},
    }


def _dmy(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d-%m-%Y")


def _items(doc_lines):
    rates = sorted({l.rate for l in doc_lines if l.taxable_rated})
    items = []
    for n, r in enumerate(rates, 1):
        t = _tot(l for l in doc_lines if l.rate == r)
        items.append({"num": n, "itm_det": {"rt": float(r), "txval": rupees(abs(t.txval)), "iamt": rupees(abs(t.igst)),
                                            "camt": rupees(abs(t.cgst)), "samt": rupees(abs(t.sgst)), "csamt": 0.0}})
    return items


def _value(doc_lines) -> int:
    return sum(abs(l.taxable) + abs(l.tax) for l in doc_lines)


def build_gstr1(month: dict) -> dict:
    lines = explode(month)
    docs = {d["doc_id"]: d for d in month["documents"]}
    by_doc: dict[str, list[TaxLine]] = {}
    for l in lines:
        if l.kind in ("sales_invoice", "credit_note_issued"):
            by_doc.setdefault(l.doc_id, []).append(l)
    b2b, b2cl, cdnr, b2cs, nil = {}, {}, {}, {}, {}
    hsn = {"hsn_b2b": {}, "hsn_b2c": {}}
    sales_by_number = {d["number"]: d for d in month["documents"] if d["kind"] == "sales_invoice"}
    for doc_id in sorted(by_doc):
        d, dl = docs[doc_id], by_doc[doc_id]
        reg, inter = bool(d["counterparty"].get("gstin")), dl[0].inter
        for l in dl:
            hsn["hsn_b2b" if reg else "hsn_b2c"].setdefault((l.hsn, l.rate or Fraction(0)), []).append(l)
            if not l.taxable_rated:
                key = ("INTR" if inter else "INTRA") + ("B2B" if reg else "B2C")
                row = nil.setdefault(key, [0, 0, 0])
                row[2 if l.rate is None else 1] += l.taxable
        items = _items(dl)
        to_b2cs = False
        if d["kind"] == "sales_invoice":
            if reg and items:
                b2b.setdefault(d["counterparty"]["gstin"], []).append(
                    {"inum": d["number"], "idt": _dmy(d["date"]), "val": rupees(_value(dl)), "pos": d["place_of_supply"],
                     "rchrg": "N", "inv_typ": "R", "itms": items})
            elif not reg and inter and _value(dl) > B2CL_LIMIT_PAISE and items:
                b2cl.setdefault(d["place_of_supply"], []).append(
                    {"inum": d["number"], "idt": _dmy(d["date"]), "val": rupees(_value(dl)), "itms": items})
            elif not reg:
                to_b2cs = True
        else:
            if reg and items:
                cdnr.setdefault(d["counterparty"]["gstin"], []).append(
                    {"ntty": "C", "nt_num": d["number"], "nt_dt": _dmy(d["date"]), "val": rupees(_value(dl)),
                     "pos": d["place_of_supply"], "rchrg": "N", "inv_typ": "R", "itms": items})
            elif not reg:
                orig = sales_by_number.get(d.get("original_number") or "")
                if inter and orig and _value(by_doc.get(orig["doc_id"], [])) > B2CL_LIMIT_PAISE:
                    raise ValueError(f"out of scope: credit note {d['number']} against a B2CL invoice")
                to_b2cs = True
        if to_b2cs:
            for l in dl:
                if l.taxable_rated:
                    b2cs.setdefault(("INTER" if l.inter else "INTRA", l.pos, l.rate), Totals()).add(l)

    def hsn_rows(groups):
        rows = []
        for n, ((code, rate), ls) in enumerate(sorted(groups.items()), 1):
            t = _tot(ls)
            rows.append({"num": n, "hsn_sc": code, "desc": ls[0].description[:30], "uqc": ls[0].uqc,
                         "qty": float(sum(l.qty for l in ls)), "rt": float(rate), **t.tax_json()})
        return rows

    return {
        "gstin": month["business"]["gstin"],
        "fp": _period(month),
        "b2b": [{"ctin": k, "inv": sorted(v, key=lambda x: x["inum"])} for k, v in sorted(b2b.items())],
        "b2cl": [{"pos": k, "inv": sorted(v, key=lambda x: x["inum"])} for k, v in sorted(b2cl.items())],
        "b2cs": [{"sply_ty": ty, "pos": pos, "typ": "OE", "rt": float(rt), **t.tax_json()}
                 for (ty, pos, rt), t in sorted(b2cs.items())],
        "cdnr": [{"ctin": k, "nt": sorted(v, key=lambda x: x["nt_num"])} for k, v in sorted(cdnr.items())],
        "nil": {"inv": [{"sply_ty": k, "nil_amt": rupees(v[0]), "expt_amt": rupees(v[1]), "ngsup_amt": rupees(v[2])}
                        for k, v in sorted(nil.items())]},
        "hsn": {k: hsn_rows(v) for k, v in hsn.items()},
    }


@dataclass
class SetOff:
    cash: dict = field(default_factory=dict)
    carry: dict = field(default_factory=dict)
    used: dict = field(default_factory=dict)


def set_off(liability: dict[str, int], credit: dict[str, int]) -> SetOff:
    liab, cred, used = dict(liability), dict(credit), {}

    def apply(src, dst, cap=None):
        amt = min(cred[src], liab[dst], cap if cap is not None else cred[src])
        if amt > 0:
            cred[src] -= amt
            liab[dst] -= amt
            used[f"{src}->{dst}"] = used.get(f"{src}->{dst}", 0) + amt

    apply("igst", "igst")
    for h in ("cgst", "sgst"):
        apply("igst", h, cap=max(0, liab[h] - cred[h]))
    apply("igst", "cgst")
    apply("igst", "sgst")
    apply("cgst", "cgst")
    apply("cgst", "igst")
    apply("sgst", "sgst")
    apply("sgst", "igst")
    return SetOff(cash=liab, carry=cred, used=used)


def build_summary(month: dict) -> dict:
    lines = explode(month)
    out_rated = [l for l in lines if l.kind in ("sales_invoice", "credit_note_issued") and l.taxable_rated]
    itc = [l for l in lines if l.kind in ("purchase_invoice", "credit_note_received") and l.taxable_rated
           and l.claimable and not l.blocked]
    liab = {h: sum(getattr(l, h) for l in out_rated) for h in HEADS}
    cred = {h: sum(getattr(l, h) for l in itc) for h in HEADS}
    for h in HEADS:  # negative liability becomes extra credit; negative credit becomes extra liability
        if liab[h] < 0:
            cred[h], liab[h] = cred[h] - liab[h], 0
        if cred[h] < 0:
            liab[h], cred[h] = liab[h] - cred[h], 0
    so = set_off(liab, cred)
    deferred = {}
    for l in lines:
        if l.kind == "purchase_invoice" and not l.claimable and l.rate is not None and l.tax:
            deferred[l.doc_id] = deferred.get(l.doc_id, 0) + l.tax
    return {
        "cash_payable": {h: rupees(so.cash[h]) for h in HEADS},
        "cash_payable_total": rupees(sum(so.cash.values())),
        "credit_carried_forward": {h: rupees(so.carry[h]) for h in HEADS},
        "itc_used": {k: rupees(v) for k, v in sorted(so.used.items())},
        "itc_deferred_total": rupees(sum(deferred.values())),
        "itc_deferred_docs": sorted(deferred),
    }


def compute_returns(month: dict) -> dict:
    return {"gstr1": build_gstr1(month), "gstr3b": build_gstr3b(month), "summary": build_summary(month)}
