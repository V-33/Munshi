"""Run every case through the pipeline (oracle reviewer), verify it, score it against its answer key.

    python -m evals --cases cases --out runs [--generate 20 --seed 1]

Writes evals/results/latest.md and latest.json. Fails (exit 1) if a headline metric drops below its floor.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from munshi.llm import get_router
from munshi.pipeline import Case
from verifier.project import diff, project
from verifier.verify import verify

from .oracle import Oracle

FLOORS = {"return_exact_pct": 90.0, "returns_identical_pct": 90.0, "verify_pass_pct": 100.0, "silent_error_cases": 0}
INFO_TYPES = {"missing_document"}
# A figure read once because no second reader answered (in replay mode, a read with no recording). Reported apart.
READ_ONCE = "unconfirmed_read"


def _extraction_scores(case: Case, truth_by_file: dict) -> Counter:
    c = Counter()
    for rec in case.records.values():
        d = rec.get("doc")
        if d is None or d.method in ("manual", "register"):
            continue
        t = truth_by_file.get(d.file)
        if t is None:
            continue
        sales = t["kind"] in ("sales_invoice", "credit_note_issued")
        fields = {
            "number": d.number == t["number"],
            "date": d.date == t["date"],
            "gstin": (d.buyer_gstin if sales else d.seller_gstin) == t["counterparty"]["gstin"],
            "line_count": len(d.lines) == len(t["lines"]),
        }
        for a, b in zip(d.lines, t["lines"]):
            fields.setdefault("hsn", True)
            fields.setdefault("taxable_value", True)
            fields["hsn"] &= a.hsn == b["hsn"]
            fields["taxable_value"] &= f"{a.taxable_value:.2f}" == b["taxable_value"]
        for k, v in fields.items():
            c[f"{k}_total"] += 1
            c[f"{k}_ok"] += bool(v)
        c["docs"] += 1
        c[f"method:{d.method}"] += 1
    return c


# Free text a person types or the invoice prints; not a figure the portal checks against anything.
FREE_TEXT = {"desc"}


def field_diffs(want, got, path=""):
    """Every place where a produced return differs from the answer key's, field for field (not only the figures
    `project` compares: also units, quantities, rates, dates, places of supply and the HSN summary)."""
    if isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(set(want) | set(got)):
            if k in FREE_TEXT:
                continue
            if k not in want or k not in got:
                yield f"{path}.{k}", want.get(k, "<missing>"), got.get(k, "<missing>")
            else:
                yield from field_diffs(want[k], got[k], f"{path}.{k}")
    elif isinstance(want, list) and isinstance(got, list):
        if len(want) != len(got):
            yield f"{path}.length", len(want), len(got)
            return
        for i, (a, b) in enumerate(zip(want, got)):
            yield from field_diffs(a, b, f"{path}[{i}]")
    elif want != got:
        yield path, want, got


def run_case(case_dir: Path, out: Path) -> dict:
    ak = case_dir / "answer_key"
    oracle = Oracle(ak)
    router = get_router()
    n0 = len(router.log)
    t0 = time.time()
    case = Case(case_dir / "inputs", out / case_dir.name, case_dir.name)
    status = case.run(oracle)
    secs = time.time() - t0
    res = {"case": case_dir.name, "status": status, "seconds": round(secs, 2)}
    if status != "done":
        res["error"] = case.qa
        return res
    outdir = out / case_dir.name / "outputs"
    L = lambda p: json.loads(p.read_text())  # noqa: E731
    got = project(L(outdir / "gstr1.json"), L(outdir / "gstr3b.json"), L(outdir / "summary.json"))
    exp = L(ak / "expected.json")
    d = diff(exp, got)
    res["diff"] = d[:10]
    res["exact_3b"] = not [x for x in d if x[0].startswith("3b.")]
    res["exact_1"] = not [x for x in d if x[0].startswith("g1.")]
    res["exact_all"] = not d
    fields = [(f"{name}{p}", a, b) for name in ("gstr1", "gstr3b")
              for p, a, b in field_diffs(L(ak / f"{name}.json"), L(outdir / f"{name}.json"))]
    res["identical"] = not fields
    res["field_diffs"] = fields[:10]
    res["cash_error"] = abs(exp.get("sum.cash_total", 0) - got.get("sum.cash_total", 0))
    v = verify(outdir, case_dir / "inputs")
    res["verified"] = all(c["passed"] for c in v)
    res["verify_failures"] = [c["check"] for c in v if not c["passed"]]

    # escalations
    items = [i for i in case.review.values() if i.status != "withdrawn"]
    touched = [i for i in items if i.answered_by and i.type not in INFO_TYPES]
    manual_files = {i.id.split(":", 1)[1] for i in items if i.type == "unreadable_document"}
    expected = L(ak / "escalations.json")
    caught, missed, covered = [], [], []
    for e in expected:
        hit = any(i.type == e["type"] and (e["ref"] in i.refs or i.id.endswith(e["ref"])) for i in items)
        if hit:
            caught.append(e)
        elif e["ref"] in manual_files:
            covered.append(e)  # the document went to a human for keying, who saw it whole
        else:
            missed.append(e)
    exp_keys = {(e["type"], e["ref"]) for e in expected}
    res["read_once"] = sum(1 for i in items if i.type == READ_ONCE)
    extra = [i.id for i in items if i.type not in {"unreadable_document", READ_ONCE} | INFO_TYPES
             and not any((i.type, r) in exp_keys for r in i.refs + [i.id.split(":", 1)[1]])]
    res.update(human_touches=len(touched), manual_entry=len(manual_files), escalations_expected=len(expected),
               escalations_caught=len(caught), escalations_covered_by_manual=len(covered),
               escalations_missed=[f"{e['type']}:{e['ref']}" for e in missed], unexpected_escalations=extra,
               no_touch=len(touched) == 0)

    # bank reconciliation vs truth
    truth = {r["ref"]: r for r in L(ak / "bank.json")}
    tp = fp = fn = 0
    for t in case.bank:
        want = set(truth.get(t.ref, {}).get("docs", []))
        have = set(t.matched_docs)
        tp += bool(want and have == want)
        fp += bool(have and have != want)
        fn += bool(want and have != want)
    res.update(bank_tp=tp, bank_fp=fp, bank_fn=fn)
    truth_by_file = {dd["source"]["file"]: dd for dd in L(ak / "month.json")["documents"]}
    res["extraction"] = dict(_extraction_scores(case, truth_by_file))
    res["models"] = dict(Counter(f"{c.provider}/{c.model}" for c in router.log[n0:] if c.ok))
    return res


def summarise(results: list[dict]) -> dict:
    done = [r for r in results if r["status"] == "done"]
    n = len(results)
    pct = lambda k: round(100 * sum(1 for r in done if r.get(k)) / n, 1) if n else 0.0  # noqa: E731
    ext = Counter()
    for r in done:
        ext.update(r["extraction"])
    fields = sorted({k[:-6] for k in ext if k.endswith("_total")})
    tp, fp, fn = (sum(r[k] for r in done) for k in ("bank_tp", "bank_fp", "bank_fn"))
    exp = sum(r["escalations_expected"] for r in done)
    caught = sum(r["escalations_caught"] + r["escalations_covered_by_manual"] for r in done)
    models = Counter()
    for r in done:
        models.update(r["models"])
    return {
        "cases": n,
        "completed": len(done),
        "return_exact_pct": pct("exact_all"),
        "gstr3b_exact_pct": pct("exact_3b"),
        "gstr1_exact_pct": pct("exact_1"),
        "returns_identical_pct": pct("identical"),
        "verify_pass_pct": pct("verified"),
        "mean_cash_error_rs": round(sum(r["cash_error"] for r in done) / max(1, len(done)), 2),
        # The oracle answers every escalated item correctly, so any figure still wrong was never flagged.
        "silent_error_cases": sum(1 for r in done if not (r["exact_all"] and r["identical"])),
        "escalation_recall_pct": round(100 * caught / exp, 1) if exp else 100.0,
        "unexpected_escalations": sum(len(r["unexpected_escalations"]) for r in done),
        "no_touch_pct": pct("no_touch"),
        "human_touches_per_case": round(sum(r["human_touches"] for r in done) / max(1, len(done)), 2),
        "manual_entry_per_case": round(sum(r["manual_entry"] for r in done) / max(1, len(done)), 2),
        "read_once_per_case": round(sum(r.get("read_once", 0) for r in done) / max(1, len(done)), 2),
        "bank_match_precision_pct": round(100 * tp / (tp + fp), 1) if tp + fp else 100.0,
        "bank_match_recall_pct": round(100 * tp / (tp + fn), 1) if tp + fn else 100.0,
        "extraction_field_accuracy_pct": {f: round(100 * ext[f + "_ok"] / ext[f + "_total"], 1) for f in fields},
        "extraction_docs": ext["docs"],
        "extraction_methods": {k[7:]: v for k, v in ext.items() if k.startswith("method:")},
        "seconds_per_case": round(sum(r["seconds"] for r in results) / max(1, n), 2),
        "model_calls": dict(models),
    }


def to_markdown(s: dict, results: list[dict], mode: str) -> str:
    rows = [
        ("Cases", s["cases"]),
        ("Returns exactly right (every GSTR-3B figure, GSTR-1 invoice and table totals, tax payable)", f"{s['return_exact_pct']}%"),
        ("GSTR-3B exactly right", f"{s['gstr3b_exact_pct']}%"),
        ("Returns identical to the answer key, field for field (units, quantities, HSN summary too)",
         f"{s['returns_identical_pct']}%"),
        ("`make verify` passes", f"{s['verify_pass_pct']}%"),
        ("Silent errors (a wrong figure or field, no escalation)", s["silent_error_cases"]),
        ("Planted problems escalated to a human", f"{s['escalation_recall_pct']}%"),
        ("Escalations not in the answer key", s["unexpected_escalations"]),
        ("Cases closed with no human touch", f"{s['no_touch_pct']}%"),
        ("Human touches per case (incl. manual keying)", s["human_touches_per_case"]),
        ("Photos keyed in by a human per case", s["manual_entry_per_case"]),
        ("Photos with no second read, checked by a human, per case", s["read_once_per_case"]),
        ("Bank matching precision / recall", f"{s['bank_match_precision_pct']}% / {s['bank_match_recall_pct']}%"),
        ("Extraction field accuracy", ", ".join(f"{k} {v}%" for k, v in s["extraction_field_accuracy_pct"].items())),
        ("Seconds per case", s["seconds_per_case"]),
        ("Model calls served", ", ".join(f"{k}: {v}" for k, v in s["model_calls"].items()) or "none (offline)"),
    ]
    md = [f"# Munshi eval results ({mode} mode)", "", "| Metric | Value |", "|---|---|"]
    md += [f"| {a} | {b} |" for a, b in rows]
    md += ["", "| Case | Exact | Verified | Touches | Missed escalations | Diff (first) |", "|---|---|---|---|---|---|"]
    for r in results:
        md.append(f"| {r['case']} | {'yes' if r.get('exact_all') else 'no'} | {'yes' if r.get('verified') else 'no'} | "
                  f"{r.get('human_touches', '-')} | {', '.join(r.get('escalations_missed', [])) or '-'} | "
                  f"{r['diff'][0] if r.get('diff') else (r['field_diffs'][0] if r.get('field_diffs') else '-')} |")
    return "\n".join(md) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="evals")
    ap.add_argument("--cases", default="cases")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--generate", type=int, default=0, help="generate N fresh cases first")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--results", default="evals/results")
    a = ap.parse_args(argv)
    cases = Path(a.cases)
    if a.generate:
        from datagen.generate import main as gen

        gen(["--n", str(a.generate), "--seed", str(a.seed), "--out", str(cases)])
    results = []
    for cd in sorted(p for p in cases.iterdir() if (p / "answer_key").is_dir()):
        r = run_case(cd, Path(a.out))
        results.append(r)
        print(f"{r['case']:<32} {r['status']:<16} exact={r.get('exact_all')} verified={r.get('verified')} "
              f"touches={r.get('human_touches')}")
    s = summarise(results)
    out = Path(a.results)
    out.mkdir(parents=True, exist_ok=True)
    mode = get_router().mode
    (out / "latest.json").write_text(json.dumps({"summary": s, "cases": results}, indent=2, default=str))
    (out / "latest.md").write_text(to_markdown(s, results, mode))
    print(to_markdown(s, results, mode))
    bad = [k for k, floor in FLOORS.items() if (s[k] < floor if k != "silent_error_cases" else s[k] > floor)]
    if bad:
        print("BELOW FLOOR:", ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
