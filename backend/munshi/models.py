"""Schemas agreed between agents. Every agent output is validated against these before it moves on."""
from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DocType = Literal["sales_invoice", "credit_note_issued", "purchase_invoice", "credit_note_received"]
RATES = ("0", "5", "18", "40", "NONGST")


class ExtractedLine(BaseModel):
    description: str = ""
    hsn: str
    qty: float = 0
    uqc: str = "OTH"
    unit_price: Decimal | None = None
    taxable_value: Decimal
    rate_printed: str | None = None  # what the document says; the applied rate always comes from the rate table
    tax_printed: Decimal | None = None

    @field_validator("hsn", mode="before")
    @classmethod
    def _hsn(cls, v):
        return "".join(ch for ch in str(v) if ch.isdigit())


class PrintedTotals(BaseModel):
    taxable: Decimal | None = None
    igst: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    total: Decimal | None = None


class ExtractedDoc(BaseModel):
    file: str
    title: Literal["invoice", "credit_note"] = "invoice"
    number: str
    date: str  # ISO yyyy-mm-dd
    seller_name: str = ""
    seller_gstin: str | None = None
    buyer_name: str = ""
    buyer_gstin: str | None = None
    place_of_supply: str | None = None
    original_number: str | None = None
    lines: list[ExtractedLine] = Field(min_length=1)
    totals: PrintedTotals = PrintedTotals()
    notes: str | None = None
    confidence: float = 1.0
    method: str = "parser"  # parser | register | llm:<provider>/<model> | manual
    payment_mode: str | None = None  # from a POS register: CASH / UPI
    # A second, independent read of the money figures and the bill number ("read twice"):
    read_from: str | None = None  # "text" (a PDF's text layer) or "image" (a photo or scan)
    second_read: str | None = None  # who confirmed the figures: "pdf text", "GSTR-2B", "<provider>/<model>"
    unconfirmed: list[str] = []  # figures the second read did not find or read differently


class BankTxn(BaseModel):
    ref: str
    date: str
    narration: str
    withdrawal: Decimal = Decimal(0)
    deposit: Decimal = Decimal(0)
    balance: Decimal | None = None
    category: str | None = None
    matched_docs: list[str] = []
    match_note: str | None = None


class Option(BaseModel):
    key: str
    label: str


class ReviewItem(BaseModel):
    id: str
    type: str
    question: str
    options: list[Option]
    suggested: str
    impact: float = 0.0  # rupees at stake
    confidence: float = 0.0
    refs: list[str] = []
    blocking: bool = True
    status: Literal["open", "resolved", "withdrawn"] = "open"
    answer: str | None = None
    answered_by: str | None = None
    payload: dict | None = None  # e.g. manually keyed invoice fields
