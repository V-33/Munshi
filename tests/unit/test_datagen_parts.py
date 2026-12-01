import random
from decimal import Decimal

from datagen.render import inr
from datagen.world import corrupt_gstin, make_gstin
from refcalc.gstin import gstin_is_valid


def test_generated_gstins_are_valid_and_corruption_breaks_them():
    rng = random.Random(1)
    for _ in range(200):
        g = make_gstin(rng, "29")
        assert gstin_is_valid(g) and not gstin_is_valid(corrupt_gstin(rng, g))


def test_indian_number_format():
    assert inr(Decimal("106200")) == "1,06,200.00"
    assert inr(Decimal("106200"), indian=False) == "106,200.00"
    assert inr(Decimal("-999.5")) == "-999.50"
