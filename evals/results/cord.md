# Photo reader on CORD v2 receipts (replay mode)

CORD v2 (Park et al., 2019; https://huggingface.co/datasets/naver-clova-ix/cord-v2, CC BY 4.0) holds 1,000
photographed Indonesian shop receipts with hand-labelled fields. They are not GST invoices, so we score only the
fields the two share: the grand total, the number of item lines, and each line's amount. The reader is called
exactly as the pipeline calls it (same prompt, same model chain, same recordings), and we read its raw answer
leniently, so a receipt is not marked wrong just because it has no GSTIN or HSN.

    python -m evals.cord --n 100            (downloads the test split to var/cord/ on first use)

Amounts on these receipts use a dot as the thousands separator ("60.000" is 60,000 rupiah), the opposite of the
Indian invoices the prompt is written for, so two scores are given: strict (the number as returned) and
format-tolerant (also accepting a value off by exactly a factor of 1,000, i.e. the separator read as a decimal point).

| CORD v2 test split | Result |
|---|---|
| Receipts | 30 |
| Read by a model (the rest would go to a person) | 30 (100.0%) |
| Grand total right, strict / separator-tolerant | 30.0% / 36.7% |
| Number of item lines right | 26.7% |
| Line amounts found, strict / separator-tolerant | 27.8% / 30.6% of 72 |
| Models that answered | groq/openai/gpt-oss-120b (via local OCR): 18, groq/qwen/qwen3.8-27b (via local OCR): 5, groq_vision/qwen/qwen3.8-27b: 7 |
| Grand total right (separator-tolerant) when read by a vision model | 7/7 |
| Grand total right (separator-tolerant) when read by local OCR + a text model | 4/23 |
