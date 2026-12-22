# Munshi eval results (off mode)

| Metric | Value |
|---|---|
| Cases | 50 |
| Returns exactly right (every GSTR-3B figure, GSTR-1 invoice and table totals, tax payable) | 100.0% |
| GSTR-3B exactly right | 100.0% |
| Returns identical to the answer key, field for field (units, quantities, HSN summary too) | 100.0% |
| `make verify` passes | 100.0% |
| Silent errors (a wrong figure or field, no escalation) | 0 |
| Planted problems escalated to a human | 100.0% |
| Escalations not in the answer key | 0 |
| Cases closed with no human touch | 0.0% |
| Human touches per case (incl. manual keying) | 6.76 |
| Photos keyed in by a human per case | 3.22 |
| Photos with no second read, checked by a human, per case | 0.0 |
| Bank matching precision / recall | 100.0% / 100.0% |
| Extraction field accuracy | date 100.0%, gstin 100.0%, hsn 100.0%, line_count 100.0%, number 100.0%, taxable_value 100.0% |
| Seconds per case | 0.17 |
| Model calls served | none (offline) |

| Case | Exact | Verified | Touches | Missed escalations | Diff (first) |
|---|---|---|---|---|---|
| case-001-kirana | yes | yes | 4 | - | - |
| case-002-d2c_apparel | yes | yes | 10 | - | - |
| case-003-electronics | yes | yes | 5 | - | - |
| case-004-it_services | yes | yes | 3 | - | - |
| case-005-kirana | yes | yes | 7 | - | - |
| case-006-d2c_apparel | yes | yes | 6 | - | - |
| case-007-electronics | yes | yes | 7 | - | - |
| case-008-it_services | yes | yes | 6 | - | - |
| case-009-kirana | yes | yes | 6 | - | - |
| case-010-d2c_apparel | yes | yes | 5 | - | - |
| case-011-electronics | yes | yes | 6 | - | - |
| case-012-it_services | yes | yes | 2 | - | - |
| case-013-kirana | yes | yes | 7 | - | - |
| case-014-d2c_apparel | yes | yes | 3 | - | - |
| case-015-electronics | yes | yes | 3 | - | - |
| case-016-it_services | yes | yes | 5 | - | - |
| case-017-kirana | yes | yes | 6 | - | - |
| case-018-d2c_apparel | yes | yes | 6 | - | - |
| case-019-electronics | yes | yes | 9 | - | - |
| case-020-it_services | yes | yes | 4 | - | - |
| case-021-kirana | yes | yes | 9 | - | - |
| case-022-d2c_apparel | yes | yes | 5 | - | - |
| case-023-electronics | yes | yes | 5 | - | - |
| case-024-it_services | yes | yes | 5 | - | - |
| case-025-kirana | yes | yes | 9 | - | - |
| case-026-d2c_apparel | yes | yes | 5 | - | - |
| case-027-electronics | yes | yes | 7 | - | - |
| case-028-it_services | yes | yes | 5 | - | - |
| case-029-kirana | yes | yes | 8 | - | - |
| case-030-d2c_apparel | yes | yes | 7 | - | - |
| hard-001-kirana | yes | yes | 12 | - | - |
| hard-002-d2c_apparel | yes | yes | 8 | - | - |
| hard-003-electronics | yes | yes | 7 | - | - |
| hard-004-it_services | yes | yes | 7 | - | - |
| hard-005-kirana | yes | yes | 6 | - | - |
| hard-006-d2c_apparel | yes | yes | 7 | - | - |
| hard-007-electronics | yes | yes | 8 | - | - |
| hard-008-it_services | yes | yes | 7 | - | - |
| hard-009-kirana | yes | yes | 9 | - | - |
| hard-010-d2c_apparel | yes | yes | 9 | - | - |
| hard-011-electronics | yes | yes | 10 | - | - |
| hard-012-it_services | yes | yes | 6 | - | - |
| hard-013-kirana | yes | yes | 10 | - | - |
| hard-014-d2c_apparel | yes | yes | 7 | - | - |
| hard-015-electronics | yes | yes | 9 | - | - |
| hard-016-it_services | yes | yes | 7 | - | - |
| hard-017-kirana | yes | yes | 8 | - | - |
| hard-018-d2c_apparel | yes | yes | 9 | - | - |
| hard-019-electronics | yes | yes | 10 | - | - |
| hard-020-it_services | yes | yes | 7 | - | - |
