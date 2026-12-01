"""Outside benchmark: Munshi's photo reader on CORD v2 receipts, a public dataset we did not make.

CORD v2 (Park et al., 2019; https://huggingface.co/datasets/naver-clova-ix/cord-v2, CC BY 4.0) holds 1,000
photographed Indonesian shop receipts with hand-labelled fields. They are not GST invoices, so we score only the
fields the two share: the grand total, the number of item lines, and each line's amount. The reader is called
exactly as the pipeline calls it (same prompt, same model chain, same recordings), and we read its raw answer
leniently, so a receipt is not marked wrong just because it has no GSTIN or HSN.

    python -m evals.cord --n 100            (downloads the test split to var/cord/ on first use)

Amounts on these receipts use a dot as the thousands separator ("60.000" is 60,000 rupiah), the opposite of the
Indian invoices the prompt is written for, so two scores are given: strict (the number as returned) and
format-tolerant (also accepting a value off by exactly a factor of 1,000, i.e. the separator read as a decimal point).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from munshi.agents.extraction import SYSTEM
from munshi.llm import get_router
from munshi.llm.base import Image, LLMRequest, NotAvailable
from munshi.paths import ROOT

URL = ("https://huggingface.co/datasets/naver-clova-ix/cord-v2/resolve/main/data/"
       "test-00000-of-00001-9c204eb3f4e11791.parquet")
CACHE = ROOT / "var" / "cord" / "test.parquet"


def truth_amount(s) -> int | None:
    """CORD labels as printed: '60.000', '17500', '1,591,600', '60.000,00'. Returns whole rupiah."""
    if s is None:
        return None
    s = re.sub(r"[^\d.,]", "", str(s))
    s = re.sub(r"[.,]\d{2}$", "", s) if re.search(r"[.,]\d{3}[.,]\d{2}$|^\d+[.,]\d{2}$", s) else s
    digits = re.sub(r"\D", "", s)
    return int(digits) if digits else None


def model_amount(v) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        return None


def same(got: Decimal | None, want: int | None) -> tuple[bool, bool]:
    """(strict, format_tolerant)"""
    if got is None or want is None:
        return False, False
    strict = got == want
    return strict, strict or got * 1000 == want


def load(n: int):
    import pyarrow.parquet as pq

    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, CACHE)
    t = pq.read_table(CACHE)
    for i in range(min(n, t.num_rows)):
        img = t.column("image")[i].as_py()
        gt = json.loads(t.column("ground_truth")[i].as_py())["gt_parse"]
        menu = gt.get("menu") or []
        menu = menu if isinstance(menu, list) else [menu]
        yield i, img["bytes"], {"total": truth_amount((gt.get("total") or {}).get("total_price")),
                                "lines": [truth_amount(m.get("price")) for m in menu]}


def run(n: int) -> dict:
    router = get_router()
    c, rows = Counter(), []
    for i, image, truth in load(n):
        t0 = time.time()
        req = LLMRequest("extract_invoice", SYSTEM, "Extract the fields from this document image.", [Image(image, "image/png")])
        try:
            res = router.complete(req)
            data, model = res.data or {}, f"{res.provider}/{res.model}"
        except NotAvailable as e:
            c["unread"] += 1
            rows.append({"i": i, "read": False, "why": str(e)[:120]})
            continue
        c["read"] += 1
        c[f"model:{model}"] += 1
        got_total = model_amount((data.get("totals") or {}).get("total"))
        s, f = same(got_total, truth["total"])
        c["total_strict"] += s
        c["total_tolerant"] += f
        lines = data.get("lines") or []
        got_lines = [model_amount(l.get("taxable_value") if isinstance(l, dict) else None) for l in lines]
        c["lines_count_ok"] += len(got_lines) == len(truth["lines"])
        # each true line amount found among the returned amounts (order-free, each used once)
        pool_s, pool_f = list(got_lines), list(got_lines)
        for want in truth["lines"]:
            c["line_amounts"] += 1
            hit = next((g for g in pool_s if same(g, want)[0]), None)
            if hit is not None:
                pool_s.remove(hit)
                c["line_strict"] += 1
            hit = next((g for g in pool_f if same(g, want)[1]), None)
            if hit is not None:
                pool_f.remove(hit)
                c["line_tolerant"] += 1
        rows.append({"i": i, "read": True, "model": model, "total": [str(got_total), truth["total"]],
                     "lines": [len(got_lines), len(truth["lines"])], "seconds": round(time.time() - t0, 1)})
    return {"n": n, "counts": dict(c), "rows": rows}


def pct(a, b):
    return f"{round(100 * a / b, 1)}%" if b else "-"


def report(r: dict) -> str:
    c = r["counts"]
    read = c.get("read", 0)
    models = ", ".join(f"{k[6:]}: {v}" for k, v in sorted(c.items()) if k.startswith("model:")) or "none"
    rows = [
        ("Receipts", r["n"]),
        ("Read by a model (the rest would go to a person)", f"{read} ({pct(read, r['n'])})"),
        ("Grand total right, strict / separator-tolerant", f"{pct(c.get('total_strict', 0), read)} / {pct(c.get('total_tolerant', 0), read)}"),
        ("Number of item lines right", pct(c.get("lines_count_ok", 0), read)),
        ("Line amounts found, strict / separator-tolerant",
         f"{pct(c.get('line_strict', 0), c.get('line_amounts', 0))} / {pct(c.get('line_tolerant', 0), c.get('line_amounts', 0))} of {c.get('line_amounts', 0)}"),
        ("Models that answered", models),
    ]
    for label, is_ocr in (("a vision model", False), ("local OCR + a text model", True)):
        rs = [x for x in r["rows"] if x.get("read") and ("via local OCR" in x["model"]) == is_ocr]
        ok = sum(1 for x in rs if x["total"][1] is not None and x["total"][0] != "None"
                 and Decimal(x["total"][0]) in (x["total"][1], Decimal(x["total"][1]) / 1000))
        rows.append((f"Grand total right (separator-tolerant) when read by {label}", f"{ok}/{len(rs)}"))
    return "\n".join(["| CORD v2 test split | Result |", "|---|---|"] + [f"| {a} | {b} |" for a, b in rows]) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="evals.cord")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--results", default="evals/results")
    a = ap.parse_args(argv)
    r = run(a.n)
    md = report(r)
    out = Path(a.results)
    out.mkdir(parents=True, exist_ok=True)
    mode = get_router().mode
    (out / "cord.md").write_text(f"# Photo reader on CORD v2 receipts ({mode} mode)\n\n" + __doc__.split("\n\n", 1)[1] + "\n" + md)
    (out / "cord.json").write_text(json.dumps(r, indent=1))
    print(md)


if __name__ == "__main__":
    main()
