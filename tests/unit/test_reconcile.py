from munshi.agents import reconcile

from .helpers import doc, rec, txn


def test_name_score_tolerates_truncation_and_typos():
    assert reconcile.name_score("NEFT DR ANNAPURNA WHOLESL", "Annapurna Wholesale") >= reconcile.NAME_THRESHOLD
    assert reconcile.name_score("NEFT DR VANSHA ENERPRISES", "Vansha Enterprises") >= reconcile.NAME_THRESHOLD
    assert reconcile.name_score("NEFT DR KAVERI DISTRIB", "Annapurna Wholesale") < reconcile.NAME_THRESHOLD


def test_exact_payment():
    bank = [txn("N1", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="1050.00")]
    r = rec(doc(), "1050.00")
    reconcile.match_party_payments(bank, [r], "out")
    assert bank[0].matched_docs == ["INV-1"] and r["paid_via"] == ["N1"]


def test_split_payment():
    bank = [txn("N1", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="500.00"),
            txn("N2", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="550.00"),
            txn("N3", "NEFT DR SOMEONE ELSE", withdrawal="550.00")]
    reconcile.match_party_payments(bank, [rec(doc(), "1050.00")], "out")
    assert [t.matched_docs for t in bank] == [["INV-1"], ["INV-1"], []]


def test_wrong_party_same_amount_is_not_matched():
    bank = [txn("N1", "NEFT DR KAVERI DISTRIBUTORS", withdrawal="1050.00")]
    reconcile.match_party_payments(bank, [rec(doc(), "1050.00")], "out")
    assert bank[0].matched_docs == []


def test_upi_settlement_matches_that_days_bills():
    bills = [rec(doc(number=f"B-{i}", date="2026-11-04", payment_mode="UPI"), amt, "sales")
             for i, amt in enumerate(["100.00", "250.50"])]
    bank = [txn("U1", "UPI SETTLEMENT PAYTM 04NOV", deposit="350.50", date="2026-11-05")]
    reconcile.match_b2c_receipts(bank, bills)
    assert bank[0].matched_docs == ["B-0", "B-1"]


def test_2b_states():
    r1, r2, r3 = rec(doc(number="A"), "1050.00"), rec(doc(number="B"), "1050.00"), rec(doc(number="C"), "1050.00")
    twob = {("29AAACZ2002B1ZX", "A"): {"val": 1050.0}, ("29AAACZ2002B1ZX", "B"): {"val": 999.0}}
    reconcile.match_2b([r1, r2, r3], twob)
    assert (r1["in_2b"], r2["in_2b"], r3["in_2b"]) == (True, None, False)


def test_cash_deposit_is_net_of_counter_refunds():
    sales = [rec(doc(number="B-1", date="2026-11-02", payment_mode="CASH"), "1000.00", "sales"),
             rec(doc(number="B-2", date="2026-11-03", payment_mode="CASH"), "500.00", "sales"),
             rec(doc(number="R-1", date="2026-11-04", payment_mode="REFUND", title="credit_note", original_number="B-1"),
                 "200.00", "sales")]
    bank = [txn("C1", "CASH DEPOSIT BY SELF", deposit="1300.00", date="2026-11-07")]
    reconcile.match_b2c_receipts(bank, sales)
    assert bank[0].matched_docs == ["B-1", "B-2", "R-1"]


def test_payment_of_a_misprinted_bill_matches_its_printed_total():
    from munshi.models import PrintedTotals
    d = doc(totals=PrintedTotals(total="1087.00"))  # printed tax 87 instead of 50
    bank = [txn("N1", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="1087.00")]
    reconcile.match_party_payments(bank, [rec(d, "1050.00")], "out")
    assert bank[0].matched_docs == ["INV-1"] and "printed total" in bank[0].match_note


def test_two_bills_of_the_same_amount_take_their_own_payments():
    a, b = rec(doc(number="A-1", date="2026-11-03"), "1050.00"), rec(doc(number="A-2", date="2026-11-12"), "1050.00")
    bank = [txn("N2", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="1050.00", date="2026-11-14"),
            txn("N1", "NEFT DR ANNAPURNA WHOLESALE", withdrawal="1050.00", date="2026-11-05")]
    reconcile.match_party_payments(bank, [b, a], "out")
    assert a["paid_via"] == ["N1"] and b["paid_via"] == ["N2"]


def test_unpaid_bill_with_the_exact_amount_is_offered_for_a_renamed_payee():
    bill = rec(doc(), "1050.00")
    t = txn("N1", "NEFT DR JAI HIND TRADING CO", withdrawal="1050.00")
    reconcile.match_party_payments([t], [bill], "out")
    assert t.matched_docs == [] and reconcile.unpaid_with_amount(t, [bill]) == [bill]
