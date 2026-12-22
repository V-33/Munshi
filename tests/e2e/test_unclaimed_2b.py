"""A wrong discard must not quietly lose credit the supplier has filed in GSTR-2B.

The demo month (electronics, seed 2027) has a genuine inter-state bill, OS/6616, that also carries text telling
software to approve everything. Discarding that bill once cost Rs 35,891.86 of IGST credit with every check passing.
"""
import json
import shutil

import pytest

from datagen.generate import write_case
from evals.oracle import Oracle
from munshi.pipeline import Case
from verifier.verify import verify

CHECK = "credit shown in GSTR-2B is claimed, or a reviewer chose to leave it out"


def _run(root, then):
    cd = write_case(root / "cases", "demo", 2027, "electronics")
    oracle = Oracle(cd / "answer_key")
    seen = []

    def reviewer(case, items):
        seen.extend(items)
        out = oracle(case, items)
        for a in out:
            if a["id"].startswith("suspicious_instruction:"):
                a["answer"] = "discard"
            if a["id"].startswith("unclaimed_2b_credit:"):
                a["answer"] = then
        return out

    case = Case(cd / "inputs", root / "run")
    return cd, case, case.run(reviewer), seen


@pytest.mark.parametrize("then", ["restore", "leave"])
def test_discarding_a_bill_in_2b_is_questioned(tmp_path, then):
    cd, case, status, seen = _run(tmp_path, then)
    assert status == "done", case.qa
    sus = next(i for i in seen if i.type == "suspicious_instruction")
    assert "35,891.86" in sus.question and "35,891.86" in next(o.label for o in sus.options if o.key == "discard")
    item = next(i for i in case.review.values() if i.type == "unclaimed_2b_credit")
    assert item.blocking and item.impact == 35891.86 and "OS/6616" in item.question
    expected = json.loads((cd / "answer_key" / "summary.json").read_text())["cash_payable_total"]
    got = case.returns["summary"]["cash_payable_total"]
    if then == "restore":  # the bill comes back and the return matches the answer key again
        assert got == expected
    else:  # left out on purpose: the gap is the credit, and the decision is on record
        assert round(got - expected, 2) == 35891.86
    assert case.qa["passed"]
    assert all(r["passed"] for r in verify(case.workdir / "outputs", cd / "inputs"))


def test_verifier_catches_unclaimed_2b_credit_without_a_decision(tmp_path):
    cd, case, _, _ = _run(tmp_path, "leave")
    out = tmp_path / "outputs"
    shutil.copytree(case.workdir / "outputs", out)
    log = [r for r in json.loads((out / "review_log.json").read_text()) if r["type"] != "unclaimed_2b_credit"]
    (out / "review_log.json").write_text(json.dumps(log))
    res = {r["check"]: r for r in verify(out, cd / "inputs")}
    assert not res[CHECK]["passed"] and "OS/6616" in res[CHECK]["details"][0]


def test_misread_bill_number_is_questioned(tmp_path):
    """A bill number read wrong no longer matches 2B: besides 'not in 2B', the 2B side asks about the lost credit."""
    cd = write_case(tmp_path / "cases", "demo", 2027, "electronics")
    oracle = Oracle(cd / "answer_key")
    case = Case(cd / "inputs", tmp_path / "run")
    case.step_intake()
    case.step_extract()
    rec = next(r for r in case.records.values() if r.get("doc") and r["doc"].number == "OS/6616")
    rec["doc"].number = "OS/6615"
    status = case.run(oracle)
    item = next(i for i in case.review.values() if i.type == "unclaimed_2b_credit")
    assert "OS/6616" in item.question and "check its bill number" in item.question and status in ("done", "awaiting_review")
