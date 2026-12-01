"""Generate fresh cases, run the whole pipeline offline, check against the answer key and the verifier."""
import json
import shutil
from pathlib import Path

import pytest

from datagen.generate import write_case
from evals.oracle import Oracle
from munshi.pipeline import Case
from verifier.project import diff, project
from verifier.verify import verify


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    root = tmp_path_factory.mktemp("e2e")
    out = []
    plan = [(arch, False) for arch in ["kirana", "d2c_apparel", "electronics", "it_services"]] + [("kirana", True), ("electronics", True)]
    for i, (arch, hard) in enumerate(plan):
        cd = write_case(root / "cases", f"t{i}-{arch}{'-hard' if hard else ''}", 1000 + i, arch, hard=hard)
        case = Case(cd / "inputs", root / "runs" / cd.name)
        status = case.run(Oracle(cd / "answer_key"))
        out.append((cd, case, status))
    return out


def test_all_done_and_exact(runs):
    for cd, case, status in runs:
        assert status == "done", case.qa
        o = case.workdir / "outputs"
        got = project(*(json.loads((o / f).read_text()) for f in ("gstr1.json", "gstr3b.json", "summary.json")))
        assert diff(json.loads((cd / "answer_key" / "expected.json").read_text()), got) == [], cd.name


def test_verify_passes(runs):
    for cd, case, _ in runs:
        res = verify(case.workdir / "outputs", cd / "inputs")
        assert all(r["passed"] for r in res), [r for r in res if not r["passed"]]


def test_verify_catches_a_changed_figure(runs, tmp_path):
    cd, case, _ = runs[0]
    o = tmp_path / "outputs"
    shutil.copytree(case.workdir / "outputs", o)
    g3 = json.loads((o / "gstr3b.json").read_text())
    g3["sup_details"]["osup_det"]["camt"] += 1.0
    (o / "gstr3b.json").write_text(json.dumps(g3))
    res = {r["check"]: r["passed"] for r in verify(o, cd / "inputs")}
    assert not res["GSTR-3B recomputed by the reference calculator matches"]


def test_verify_catches_a_swapped_source_file(runs, tmp_path):
    cd, case, _ = runs[0]
    inputs = tmp_path / "inputs"
    shutil.copytree(cd / "inputs", inputs)
    ledger = json.loads((case.workdir / "outputs" / "ledger.json").read_text())
    f = next(d["source"]["file"] for d in ledger["documents"] if d["source"]["file"].startswith("invoices/"))
    (inputs / f).write_bytes(b"not the original")
    res = {r["check"]: r["passed"] for r in verify(case.workdir / "outputs", inputs)}
    assert not res["every ledger document traces to an uploaded file (hash checked)"]


def test_verify_catches_credit_outside_2b(runs, tmp_path):
    cd, case, _ = runs[0]
    o = tmp_path / "outputs"
    shutil.copytree(case.workdir / "outputs", o)
    ledger = json.loads((o / "ledger.json").read_text())
    doc = next(d for d in ledger["documents"] if d["kind"] == "purchase_invoice")
    doc["number"] = "FAKE-1"
    (o / "ledger.json").write_text(json.dumps(ledger))
    res = {r["check"]: r["passed"] for r in verify(o, cd / "inputs")}
    assert not res["credit claimed only on documents in GSTR-2B (or approved by a reviewer)"]


def test_no_review_needed_means_no_guessing(runs):
    """Without a reviewer the case stops for review instead of guessing."""
    cd, _, _ = runs[0]
    case = Case(cd / "inputs", Path(runs[0][1].workdir.parent) / "no-reviewer")
    assert case.run(None) == "awaiting_review"
    assert case.returns is None
