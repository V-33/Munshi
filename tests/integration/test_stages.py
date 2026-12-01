"""Each stage on its own, fed perfect inputs from freshly generated answer keys (offline: no model calls)."""
import pytest

from datagen.generate import write_case
from evals import stages


@pytest.fixture(scope="module")
def cases(tmp_path_factory):
    root = tmp_path_factory.mktemp("stages")
    for i, arch in enumerate(["kirana", "d2c_apparel", "electronics", "it_services"]):
        write_case(root, f"s{i}-{arch}", 2000 + i, arch)
    return root


def test_extraction_of_pdfs(cases, monkeypatch):
    monkeypatch.setenv("MUNSHI_LLM_MODE", "off")
    import munshi.llm.router as r

    monkeypatch.setattr(r, "_router", r.Router("off"))
    e = stages.run(cases, ("extraction",))["extraction"]
    assert e["pdf_read"] == e["pdf_docs"]
    for f in ("number", "date", "gstin", "amounts", "hsn"):
        assert e[f"pdf_{f}_ok"] == e["pdf_read"], f


def test_categorisation(cases):
    c = stages.run(cases, ("categorisation",))["categorisation"]
    assert c["doc_ok"] == c["doc_total"]
    assert c.get("would_escalate", 0) == c.get("must_escalate", 0)


def test_reconciliation(cases):
    r = stages.run(cases, ("reconciliation",))["reconciliation"]
    assert r["fp"] == 0 and r["fn"] == 0 and r["2b_ok"] == r["2b_total"]


def test_tax_on_true_ledger(cases):
    t = stages.run(cases, ("tax",))["tax"]
    assert t["exact"] == t["total"]


def test_answer_keys_are_self_consistent(cases):
    """The generator's answer key must equal the reference calculator run on its own true month."""
    import json

    import refcalc
    from verifier.project import project

    for case in cases.iterdir():
        month = json.loads((case / "answer_key" / "month.json").read_text())
        r = refcalc.compute(month)
        assert project(r["gstr1"], r["gstr3b"], r["summary"]) == json.loads((case / "answer_key" / "expected.json").read_text())
