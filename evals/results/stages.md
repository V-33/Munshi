# Munshi per-stage eval

| Stage (perfect inputs) | Result |
|---|---|
| Extraction, pdfs | read 617/617; number 100.0%, date 100.0%, gstin 99.8%, amounts 100.0%, hsn 100.0% |
| Extraction, photos | read 29/161; number 100.0%, date 100.0%, gstin 86.2%, amounts 96.6%, hsn 96.6% |
| Categorisation, documents | 100.0% of 600 |
| Categorisation, bank lines without documents | 84.2% of 114 |
| Large unexplained payments sent to a person | 24/24 |
| Bank matching precision / recall (automatic) | 100.0% / 98.9% |
| Unmatched payments where the right bill is put to a person | 18/18 (the payee was paid under another trade name) |
| GSTR-2B matching | 100.0% of 620 |
| Tax tool on the true ledger | 50/50 exact |
