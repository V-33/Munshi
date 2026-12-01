"""Small builders shared by unit tests."""
from decimal import Decimal

from munshi.models import BankTxn, ExtractedDoc, ExtractedLine


def doc(number="INV-1", date="2026-11-10", seller="Annapurna Wholesale", seller_gstin="29AAACZ2002B1ZX",
        buyer="Sharma General Store", buyer_gstin="29AAAPZ1001A1ZB", pos="29", lines=None, **kw):
    lines = lines or [ExtractedLine(description="Biscuits", hsn="1905", qty=10, taxable_value=Decimal("1000.00"),
                                    rate_printed="5", tax_printed=Decimal("50.00"))]
    return ExtractedDoc(file=kw.pop("file", f"invoices/{number}.pdf"), number=number, date=date, seller_name=seller,
                        seller_gstin=seller_gstin, buyer_name=buyer, buyer_gstin=buyer_gstin, place_of_supply=pos,
                        lines=lines, **kw)


def rec(d, total, direction="purchase", account="Purchases"):
    return {"doc": d, "total": Decimal(total), "direction": direction, "account": account}


def txn(ref, narration, withdrawal="0", deposit="0", date="2026-11-15"):
    return BankTxn(ref=ref, date=date, narration=narration, withdrawal=Decimal(withdrawal), deposit=Decimal(deposit))
