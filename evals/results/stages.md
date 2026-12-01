# Munshi per-stage eval

| Stage (perfect inputs) | Result |
|---|---|
| Extraction, pdfs | read 243/243; number 100.0%, date 100.0%, gstin 99.6%, amounts 100.0%, hsn 100.0% |
| Extraction, photos | read 19/69; number 100.0%, date 100.0%, gstin 94.7%, amounts 100.0%, hsn 100.0% |
| Categorisation, documents | 100.0% of 238 |
| Categorisation, bank lines without documents | 91.1% of 45 |
| Large unexplained payments sent to a person | 9/9 |
| Bank matching precision / recall | 100.0% / 100.0% |
| GSTR-2B matching | 100.0% of 246 |
| Tax tool on the true ledger | 20/20 exact |
