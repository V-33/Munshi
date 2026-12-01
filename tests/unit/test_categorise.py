from decimal import Decimal

from munshi.agents import categorise
from munshi.models import ExtractedLine

from .helpers import doc, txn


def test_doc_account_from_hsn():
    rent = doc(lines=[ExtractedLine(hsn="997212", taxable_value=Decimal("20000"))])
    assert categorise.doc_account(rent, "purchase") == "Rent"
    assert categorise.doc_account(doc(), "purchase") == "Purchases"
    assert categorise.doc_account(doc(), "sales") == "Sales"


def test_bank_rules_win_without_a_model():
    assert categorise.categorise_bank_line(txn("1", "BANK CHARGES INCL GST", withdrawal="118"))[0] == "Bank charges"
    assert categorise.categorise_bank_line(txn("2", "ATM WDL SELF", withdrawal="5000"))[0] == "Drawings"


def test_unknown_line_without_model_is_unidentified():
    acct, conf, why = categorise.categorise_bank_line(txn("3", "UPI DR R K TRADERS", withdrawal="18400"))
    assert acct == "Unidentified" and conf == 0.0 and not why.startswith("rule:")
