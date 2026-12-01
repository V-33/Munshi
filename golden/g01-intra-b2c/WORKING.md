# G01: intra-state, B2C, one purchase (worked by hand)

Business in Karnataka (29). Every supply is within Karnataka, so CGST + SGST at half the rate each.

| Doc | Line | Taxable | Rate | CGST = taxable x rate/200 | SGST |
|---|---|---|---|---|---|
| B-0001 | Biscuits | 1,000.00 | 5% | 25.00 | 25.00 |
| B-0001 | Fresh milk (exempt) | 300.00 | 0% | - | - |
| B-0002 | Cola | 500.00 | 40% | 100.00 | 100.00 |
| PI-77 (purchase, in 2B) | Biscuits | 800.00 | 5% | 20.00 | 20.00 |

* 3.1(a) taxable = 1,000 + 500 = **1,500.00**; CGST = SGST = 25 + 100 = **125.00**.
* 3.1(c) exempt = **300.00**.
* 4(A)(5) = CGST 20.00, SGST 20.00; nothing blocked, so 4(C) is the same.
* Set-off: CGST 125 - 20 = **105.00** cash; SGST 125 - 20 = **105.00** cash. Total **210.00**.
* GSTR-1 B2CS: (INTRA, 29, 5%) 1,000 / 25 / 25 and (INTRA, 29, 40%) 500 / 100 / 100. Nil table: INTRAB2C exempt 300.
