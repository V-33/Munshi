# G04: large inter-state B2C (B2CL), small inter-state B2C, half-paisa rounding

| Doc | POS | Taxable | Rate | Tax | GSTR-1 table |
|---|---|---|---|---|---|
| D-501 AC x3, unregistered | 27 | 90,000.00 | 18% | IGST 16,200.00; value 1,06,200 > 1,00,000 | B2CL |
| D-502 T-shirts, unregistered | 33 | 3,996.00 | 5% | IGST 199.80 | B2CS INTER |
| D-503 T-shirt, unregistered | 27 | 1,234.50 | 5% | IGST 61.725 -> **61.73** (half rounds up) | B2CS INTER |
| D-504 trousers, unregistered | 29 | 2,010.10 | 5% | CGST = SGST = 50.2525 -> **50.25** | B2CS INTRA |
| DE/2026/88 AC purchase from MH, in 2B | 29 | 70,000.00 | 18% | IGST 12,600.00 | |
| BT-12 packing boxes, in 2B | 29 | 500.00 | 18% | CGST 45.00 + SGST 45.00 | |

* 3.1(a): taxable 90,000 + 3,996 + 1,234.50 + 2,010.10 = **97,240.60**; IGST 16,200 + 199.80 + 61.73 = **16,461.53**; CGST = SGST = **50.25**.
* 3.2 (inter-state to unregistered, by POS): 27 -> 91,234.50 / 16,261.73; 33 -> 3,996.00 / 199.80.
* 4(A)(5): IGST 12,600.00, CGST 45.00, SGST 45.00.
* Set-off: IGST 16,461.53 - 12,600 = **3,861.53**; CGST 50.25 - 45 = **5.25**; SGST **5.25**. Total **3,872.03**.
