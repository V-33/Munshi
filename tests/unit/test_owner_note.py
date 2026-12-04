from munshi.agents.deliverable import _same_numbers


def test_rewrite_may_regroup_numbers_and_change_words():
    plain = "You owe Rs 1,33,941.04 (IGST 0.00, CGST 50,597.06). Paid on 2026-11-12. GSTR-1 and GSTR-3B are ready."
    friendly = "Hi! Your GST this month is Rs 133,941.04 (IGST 0.00, CGST 50,597.06), paid on 2026-11-12. GSTR-1, GSTR-3B."
    assert _same_numbers(plain, friendly)


def test_rewrite_that_adds_changes_or_drops_a_figure_is_refused():
    plain = "You owe Rs 133,941.04 (CGST 50,597.06, SGST 83,343.98)."
    assert not _same_numbers(plain, "You owe Rs 133,941.04 (CGST 50,597.06, SGST 83,343.98, IGST 12.00).")
    assert not _same_numbers(plain, "You owe Rs 133,941.40 (CGST 50,597.06, SGST 83,343.98).")
    assert not _same_numbers(plain, "You owe Rs 133,941.04.")
