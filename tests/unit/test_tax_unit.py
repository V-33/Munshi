"""Tax tool building blocks, one at a time."""
from fractions import Fraction

import pytest

from munshi.tax import line_tax, round_half_away, set_off, to_paise


@pytest.mark.parametrize("s,p", [("1000.00", 100000), ("0.5", 50), ("12", 1200), ("-3.07", -307), ("1,0", None)])
def test_to_paise(s, p):
    if p is None:
        with pytest.raises(ValueError):
            to_paise(s)
    else:
        assert to_paise(s) == p


@pytest.mark.parametrize("x,want", [(Fraction(5, 2), 3), (Fraction(-5, 2), -3), (Fraction(249, 100), 2), (Fraction(251, 100), 3)])
def test_round_half_away_from_zero(x, want):
    assert round_half_away(x) == want


def test_line_tax_intra_splits_half_each():
    assert line_tax(100, Fraction(5), inter=False) == (0, 3, 3)  # Rs 1.00 at 5%: 0.025 -> 0.03 each half


def test_line_tax_inter_is_igst():
    assert line_tax(123450, Fraction(5), inter=True) == (6173, 0, 0)  # 61.725 -> 61.73


def test_set_off_igst_first_then_room_for_own_credit():
    so = set_off({"igst": 540000, "cgst": 360000, "sgst": 360000}, {"igst": 1080000, "cgst": 9000, "sgst": 9000})
    assert so.cash == {"igst": 0, "cgst": 0, "sgst": 162000}
    assert so.carry == {"igst": 0, "cgst": 0, "sgst": 0}


def test_set_off_cgst_never_pays_sgst():
    so = set_off({"igst": 0, "cgst": 0, "sgst": 500}, {"igst": 0, "cgst": 900, "sgst": 0})
    assert so.cash["sgst"] == 500 and so.carry["cgst"] == 900
