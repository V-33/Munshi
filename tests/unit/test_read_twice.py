"""Read twice: no figure a model read reaches a return on one read alone."""
from decimal import Decimal

from munshi.agents import extraction
from munshi.models import PrintedTotals
from munshi.pipeline import Case

from .helpers import doc

TEXT = """Annapurna Wholesale  GSTIN: 29AAACZ2002B1ZX
Invoice No: INV-1   Date: 10/11/2026
1  Biscuits  1905  10  100.00  1,000.00  5%  50.00
Taxable Total: 1,000.00
Invoice Total: 1,050.00"""


def _doc(**kw):
    return doc(totals=PrintedTotals(taxable=Decimal("1000.00"), total=Decimal("1050.00")), method="llm:groq/m", **kw)


def test_text_layer_confirms_a_correct_read():
    assert extraction.check_against_text(_doc(), TEXT) == []


def test_text_layer_catches_a_misread_amount_and_number():
    d = _doc(number="INV-7")
    d.totals.total = Decimal("1500.00")
    missing = extraction.check_against_text(d, TEXT)
    assert any("total 1500.00" in m for m in missing) and any("INV-7" in m for m in missing)


def test_two_image_reads_compared():
    d = _doc()
    same = {"number": "inv-1", "line_taxable_values": [1000], "taxable_total": 1000, "grand_total": 1050.0}
    assert extraction.compare_reads(d, same) == []
    off = dict(same, line_taxable_values=[1800], grand_total=1890)
    diffs = extraction.compare_reads(d, off)
    assert any("line taxable" in x for x in diffs) and any("total" in x for x in diffs)


def _case(tmp_path, gstr2b=None):
    c = Case(tmp_path, tmp_path / "work", "t")
    c.business = {"name": "Sharma General Store", "gstin": "29AAAPZ1001A1ZB", "state_code": "29", "period": "2026-11"}
    c.gstr2b = gstr2b or {}
    return c


def _check(c, d):
    r = {"key": d.file, "doc": d, "direction": "purchase", "kind": "purchase_invoice", "status": "active", "flags": [],
         "total": Decimal(0)}
    ok = c._check_doc(r)
    return ok, r, {i.type: i for i in c.review.values()}


def test_unconfirmed_pdf_read_goes_to_a_person(tmp_path):
    d = _doc(read_from="text", second_read="pdf text", unconfirmed=["total 1500.00"])
    ok, r, items = _check(_case(tmp_path), d)
    assert not ok and r["status"] == "needs_manual" and "unreadable_document" in items


def test_photo_confirmed_by_2b_needs_no_second_model(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, "second_read_image", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    c = _case(tmp_path, {("29AAACZ2002B1ZX", "INV-1"): {"val": 1050.0, "kind": "invoice"}})
    ok, r, items = _check(c, _doc(read_from="image"))
    assert ok and r["doc"].second_read == "GSTR-2B" and not items


def test_photo_reads_that_disagree_go_to_a_person(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, "second_read_image", lambda p, d: ("groq_vision/q", ["grand total 1050.00 (second read: 1500.00)"]))
    ok, r, items = _check(_case(tmp_path), _doc(read_from="image"))
    assert not ok and r["status"] == "needs_manual" and "disagree" in items["unreadable_document"].question


def test_photo_with_no_second_reader_asks_a_person_to_check(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, "second_read_image", lambda p, d: (None, []))
    c = _case(tmp_path)
    ok, r, items = _check(c, _doc(read_from="image"))
    assert ok and r["doc"].second_read == "unavailable"
    item = items["unconfirmed_read"]
    assert not item.blocking and item.impact == 1050.0
    c.resolve(item.id, "rekey")
    ok, r, items = _check(c, r["doc"])
    assert not ok and r["status"] == "needs_manual"


def test_parsed_and_keyed_reads_are_trusted(tmp_path, monkeypatch):
    monkeypatch.setattr(extraction, "second_read_image", lambda *a: (_ for _ in ()).throw(AssertionError("called")))
    for method in ("parser", "manual"):
        ok, _, items = _check(_case(tmp_path / method), doc(method=method, read_from="image"))
        assert ok and not items
