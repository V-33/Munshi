"""Reference GST calculator.

Written independently of the Munshi pipeline (it must never import `munshi`). It reads a month in the
canonical ledger format (schemas/month.schema.json) and computes the returns per docs/gst-rules.md.
It uses Decimal arithmetic; the pipeline uses integer paise. Agreement between the two is evidence.
"""
from .calc import compute, gstr1, gstr3b, summary  # noqa: F401
from .gstin import gstin_is_valid  # noqa: F401
