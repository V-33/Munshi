"""Flatten returns into comparable key -> value pairs (used by golden tests, verify and eval)."""


def _put(out, key, value):
    if value:
        out[key] = round(float(value), 2)


def project(gstr1, gstr3b, summary):
    out = {}
    sd = gstr3b["sup_details"]
    for k in ("txval", "iamt", "camt", "samt"):
        _put(out, f"3b.osup_det.{k}", sd["osup_det"][k])
    _put(out, "3b.osup_nil_exmp.txval", sd["osup_nil_exmp"]["txval"])
    _put(out, "3b.osup_nongst.txval", sd["osup_nongst"]["txval"])
    for row in gstr3b["inter_sup"]["unreg_details"]:
        _put(out, f"3b.unreg.{row['pos']}.txval", row["txval"])
        _put(out, f"3b.unreg.{row['pos']}.iamt", row["iamt"])
    itc = gstr3b["itc_elg"]
    oth = next(r for r in itc["itc_avl"] if r["ty"] == "OTH")
    rul = next(r for r in itc["itc_rev"] if r["ty"] == "RUL")
    for k in ("iamt", "camt", "samt"):
        _put(out, f"3b.itc_avl.{k}", oth[k])
        _put(out, f"3b.itc_rev.{k}", rul[k])
        _put(out, f"3b.itc_net.{k}", itc["itc_net"][k])
    for row in gstr3b["inward_sup"]["isup_details"]:
        _put(out, f"3b.inward.{row['ty']}.inter", row["inter"])
        _put(out, f"3b.inward.{row['ty']}.intra", row["intra"])
    if summary is not None:
        for h, v in summary["cash_payable"].items():
            _put(out, f"sum.cash.{h}", v)
        _put(out, "sum.cash_total", summary["cash_payable_total"])
        for h, v in summary["credit_carried_forward"].items():
            _put(out, f"sum.carry.{h}", v)
        _put(out, "sum.deferred", summary["itc_deferred_total"])
    for e in gstr1.get("b2b", []):
        for inv in e["inv"]:
            _put(out, f"g1.b2b.{e['ctin']}.{inv['inum']}.val", inv["val"])
    for e in gstr1.get("b2cl", []):
        for inv in e["inv"]:
            _put(out, f"g1.b2cl.{e['pos']}.{inv['inum']}.val", inv["val"])
    for r in gstr1.get("b2cs", []):
        for k in ("txval", "iamt", "camt", "samt"):
            _put(out, f"g1.b2cs.{r['sply_ty']}.{r['pos']}.{r['rt']:g}.{k}", r[k])
    for e in gstr1.get("cdnr", []):
        for nt in e["nt"]:
            _put(out, f"g1.cdnr.{e['ctin']}.{nt['nt_num']}.val", nt["val"])
    for r in gstr1.get("nil", {}).get("inv", []):
        for k in ("nil_amt", "expt_amt", "ngsup_amt"):
            _put(out, f"g1.nil.{r['sply_ty']}.{k}", r[k])
    return out


def diff(expected, actual, tol=0.0):
    """Return a list of (key, expected, actual) where they differ by more than tol."""
    keys = sorted(set(expected) | set(actual))
    return [(k, expected.get(k, 0.0), actual.get(k, 0.0)) for k in keys
            if abs(expected.get(k, 0.0) - actual.get(k, 0.0)) > tol + 1e-9]
