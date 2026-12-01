"""The 5 hand-worked golden cases: both calculators must match the paper working exactly."""
import json
from pathlib import Path

import pytest

import refcalc
from munshi.tax import compute_returns
from verifier.project import diff, project

GOLDEN = sorted((Path(__file__).parents[2] / "golden").iterdir())


@pytest.mark.parametrize("case", GOLDEN, ids=[g.name for g in GOLDEN])
@pytest.mark.parametrize("calc", ["refcalc", "pipeline"])
def test_golden(case, calc):
    month = json.loads((case / "month.json").read_text())
    expected = json.loads((case / "expected.json").read_text())
    r = refcalc.compute(month) if calc == "refcalc" else compute_returns(month)
    assert diff(expected, project(r["gstr1"], r["gstr3b"], r["summary"])) == []
