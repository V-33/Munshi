"""Property tests: the two tax implementations agree on random months, and invariants hold."""
from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

import refcalc
from munshi.tax import compute_returns, explode
from refcalc.gstin import check_char

BIZ = {"name": "Test Store", "gstin": "29AAAPZ1001A1ZB", "state_code": "29"}
PARTIES = [("29AAACZ2002B1Z", "29"), ("27AAACZ4004D1Z", "27"), ("33AAAFZ5005E1Z", "33"), (None, "29"), (None, "27")]
HSN = [("1905", "5"), ("8471", "18"), ("2202", "40"), ("0401", "0"), ("2710", "NONGST"), ("996331", "5")]

money = st.decimals(min_value=Decimal("0.01"), max_value=Decimal("250000"), places=2)


@st.composite
def months(draw):
    docs = []
    n = draw(st.integers(1, 12))
    for i in range(n):
        kind = draw(st.sampled_from(["sales_invoice", "purchase_invoice", "credit_note_issued", "credit_note_received"]))
        body, state = draw(st.sampled_from(PARTIES))
        gstin = body + check_char(body) if body else None
        if kind.endswith("received") or kind == "purchase_invoice":
            if not gstin:
                body, state = PARTIES[0]
                gstin = body + check_char(body)
            pos = "29"
        else:
            pos = state
        lines = []
        for _ in range(draw(st.integers(1, 3))):
            hsn, rate = draw(st.sampled_from(HSN))
            line = {"description": "x", "hsn": hsn, "qty": 1, "uqc": "NOS", "rate": rate,
                    "taxable_value": f"{draw(money):.2f}"}
            if hsn == "996331" and kind.startswith("purchase"):
                line["itc_blocked"] = True
            lines.append(line)
        d = {"doc_id": f"D{i}", "kind": kind, "number": f"N-{i}", "date": "2026-11-15",
             "counterparty": {"name": "P", "gstin": gstin, "state_code": state}, "place_of_supply": pos, "lines": lines}
        if not kind.startswith("sales") and kind != "credit_note_issued":
            d["in_gstr2b"] = draw(st.booleans())
        docs.append(d)
    return {"business": BIZ, "period": "2026-11", "documents": docs}


@settings(max_examples=300, deadline=None)
@given(months())
def test_implementations_agree(month):
    try:
        ref = refcalc.compute(month)
    except refcalc.calc.OutOfScope:
        return
    got = compute_returns(month)
    assert got == ref


@settings(max_examples=200, deadline=None)
@given(months())
def test_invariants(month):
    try:
        r = compute_returns(month)
    except ValueError:
        return
    for l in explode(month):
        if l.inter:
            assert l.cgst == 0 and l.sgst == 0
        else:
            assert l.igst == 0 and l.cgst == l.sgst
        if l.rate:
            assert abs(abs(l.tax) - abs(l.taxable) * l.rate / 100) <= 1  # within a paisa of rate x value
    g3 = r["gstr3b"]["itc_elg"]
    avl = next(x for x in g3["itc_avl"] if x["ty"] == "OTH")
    for k in ("iamt", "camt", "samt"):
        assert g3["itc_net"][k] <= avl[k] + 1e-9
    assert all(v >= 0 for v in r["summary"]["cash_payable"].values())
    assert all(v >= 0 for v in r["summary"]["credit_carried_forward"].values())
