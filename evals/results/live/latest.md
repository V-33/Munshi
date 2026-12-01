# Munshi eval results (live mode)

| Metric | Value |
|---|---|
| Cases | 20 |
| Returns exactly right (GSTR-1 and GSTR-3B, every figure) | 100.0% |
| GSTR-3B exactly right | 100.0% |
| `make verify` passes | 100.0% |
| Silent errors (wrong figure, no escalation) | 0 |
| Planted problems escalated to a human | 100.0% |
| Escalations not in the answer key | 0 |
| Cases closed with no human touch | 0.0% |
| Human touches per case (incl. manual keying) | 4.55 |
| Photos keyed in by a human per case | 2.5 |
| Bank matching precision / recall | 100.0% / 100.0% |
| Extraction field accuracy | date 100.0%, gstin 100.0%, hsn 100.0%, line_count 100.0%, number 100.0%, taxable_value 100.0% |
| Seconds per case | 9.74 |
| Model calls served | groq/openai/gpt-oss-120b: 236, gemini/gemini-3.5-flash: 27 |

| Case | Exact | Verified | Touches | Missed escalations | Diff (first) |
|---|---|---|---|---|---|
| case-001-kirana | yes | yes | 2 | - | - |
| case-002-d2c_apparel | yes | yes | 4 | - | - |
| case-003-electronics | yes | yes | 3 | - | - |
| case-004-it_services | yes | yes | 2 | - | - |
| case-005-kirana | yes | yes | 4 | - | - |
| case-006-d2c_apparel | yes | yes | 6 | - | - |
| case-007-electronics | yes | yes | 5 | - | - |
| case-008-it_services | yes | yes | 6 | - | - |
| case-009-kirana | yes | yes | 6 | - | - |
| case-010-d2c_apparel | yes | yes | 5 | - | - |
| case-011-electronics | yes | yes | 5 | - | - |
| case-012-it_services | yes | yes | 2 | - | - |
| case-013-kirana | yes | yes | 6 | - | - |
| case-014-d2c_apparel | yes | yes | 2 | - | - |
| case-015-electronics | yes | yes | 3 | - | - |
| case-016-it_services | yes | yes | 5 | - | - |
| case-017-kirana | yes | yes | 6 | - | - |
| case-018-d2c_apparel | yes | yes | 6 | - | - |
| case-019-electronics | yes | yes | 9 | - | - |
| case-020-it_services | yes | yes | 4 | - | - |
