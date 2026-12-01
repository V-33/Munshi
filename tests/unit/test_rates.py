import csv

from munshi.paths import DATA
from munshi.rates import lookup, table


def test_every_rate_is_a_current_slab():
    assert {r.rate for r in table().values()} <= {"0", "5", "18", "40", "NONGST"}


def test_no_pre_2025_slabs():
    assert not {r.rate for r in table().values()} & {"12", "28"}


def test_lookup_exact_and_prefix():
    assert lookup("1905").rate == "5"
    assert lookup("19053100").hsn == "1905"  # 8-digit code falls back to its heading
    assert lookup("9999") is None


def test_blocked_credit_flag():
    assert lookup("996331").blocked_itc and not lookup("1905").blocked_itc


def test_every_row_has_a_source_note():
    rows = list(csv.DictReader(open(DATA / "hsn_rates.csv")))
    assert rows and all(r["source_note"] for r in rows)
