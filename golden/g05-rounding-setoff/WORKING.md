# G05: exact-half rounding, a credit note received, IGST credit exceeding IGST liability

| Doc | Taxable | Rate | Tax |
|---|---|---|---|
| X-1 soap (B2C) | 1.00 | 5% | CGST = SGST = 0.025 -> **0.03** |
| X-2 toothpaste (B2C) | 10.30 | 5% | CGST = SGST = 0.2575 -> **0.26** |
| X-3 repair to Hosur Road Fuels (B2B) | 2,500.00 | 18% | CGST 225.00 + SGST 225.00; value 2,950.00 |
| YS-77 parts from Delhi, in 2B | 3,000.00 | 18% | IGST 540.00 |
| BT-RENT-11 rent, in 2B | 1,000.00 | 18% | CGST 90.00 + SGST 90.00 |
| YS-CN-3 credit note received from Delhi, in 2B | -500.00 | 18% | IGST -90.00 |

Note the B2CS row: 1.00 + 10.30 = 11.30 taxable, CGST 0.03 + 0.26 = **0.29** (per-line rounding; rounding the
total instead would give 11.30 x 2.5% = 0.2825 -> 0.28). This is why the rule says "per line".

* 3.1(a): taxable **2,511.30**; CGST = SGST = 0.03 + 0.26 + 225.00 = **225.29**.
* 4(A)(5): IGST 540 - 90 = **450.00**; CGST **90.00**; SGST **90.00**.
* Set-off:
  1. No IGST liability.
  2. Room in CGST = 225.29 - 90 = 135.29; in SGST also 135.29. IGST credit 450 -> 135.29 to CGST, 135.29 to SGST; 179.42 left.
  3. IGST credit must be used up before CGST/SGST credit (rule 88A): 90.00 more to CGST (CGST liability 0), then 89.42 to SGST (SGST liability 0.58).
  4. CGST credit 90 has nothing left to pay: carried forward **90.00**.
  5. SGST credit 90 pays 0.58: carried forward **89.42**.
* Cash payable **0.00**.
