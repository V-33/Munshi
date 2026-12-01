# G02: B2B sales intra and inter, a credit note, IGST credit used across heads

| Doc | Taxable | Rate | Tax |
|---|---|---|---|
| INV-101 to Patil Infotech (KA, POS 29) | 45,000.00 | 18% | CGST 4,050.00 + SGST 4,050.00; value 53,100.00 |
| INV-102 to Deccan Electronics (MH, POS 27) | 30,000.00 | 18% | IGST 5,400.00; value 35,400.00 |
| CN-01 to Patil Infotech, against INV-101 | -5,000.00 | 18% | CGST -450.00, SGST -450.00; value 5,900.00 |
| TN/556 from Kaveri (TN -> KA), in 2B | 60,000.00 | 18% | IGST 10,800.00 |
| KA-9 broadband from Bharat Traders (KA), in 2B | 1,000.00 | 18% | CGST 90.00 + SGST 90.00 |

* 3.1(a): taxable 45,000 + 30,000 - 5,000 = **70,000.00**; IGST **5,400.00**; CGST = SGST = 4,050 - 450 = **3,600.00**.
* 4(A)(5): IGST **10,800.00**, CGST **90.00**, SGST **90.00**.
* Set-off (docs/gst-rules.md):
  1. IGST credit 10,800 against IGST 5,400. IGST credit left 5,400.
  2. Room for IGST credit in CGST = 3,600 - own CGST credit 90 = 3,510; same for SGST = 3,510.
     Use 3,510 against CGST (IGST credit left 1,890), then 1,890 against SGST (SGST liability now 3,600 - 1,890 = 1,710).
  3. CGST credit 90 against CGST liability 90. Zero left.
  4. SGST credit 90 against SGST 1,710: SGST cash **1,620.00**.
* Cash total **1,620.00**. Nothing carried forward.
