# GST rules Munshi implements

This file is the single written statement of the rules. The reference calculator (`refcalc/`) and the
pipeline's tax tool (`backend/munshi/tax.py`) are two separate implementations of exactly these rules,
written without sharing code. If they disagree, one of them is wrong, and the tests fail.

## Scope

In scope: regular taxpayer, monthly return, one business and one month per case. B2B and B2C supplies,
intra-state (CGST + SGST) and inter-state (IGST). Nil-rated/exempt and non-GST lines. Credit notes
(issued and received). Input tax credit (ITC) matched against GSTR-2B. Blocked credit under section 17(5).

Out of scope (a document that needs any of these is escalated to a human, never guessed): composition
scheme, reverse charge, exports and SEZ supplies, e-way bills, e-invoice IRN, TDS/TCS, cess,
amendments, credit notes against B2CL invoices (`cdnur`), interest and late fee, annual return.

## Rates

Rates come only from `data/hsn_rates.csv`, built from the CBIC rate notifications as amended with
effect from 22 Sept 2025 (slabs 0, 5, 18, 40). A model may suggest an HSN code; it never supplies a rate.

## Which tax applies

* Supplier state = the first two digits of the supplier's GSTIN (for our own sales, the business's state).
* Place of supply (POS) = the state code printed on the invoice (for purchases, normally the business's state).
* Supplier state equal to POS: CGST and SGST at half the rate each. Different: IGST at the full rate.

## Rounding (written once, used by both calculators)

1. Work in paise. Taxable value per line is given to the paisa.
2. Tax is computed **per line**: IGST = round(taxable x rate / 100); CGST = SGST = round(taxable x rate / 200).
   Rounding is to the nearest paisa, halves rounded away from zero.
3. Credit notes are computed the same way on their (positive) values and then subtracted.
4. Every total in a return is the exact sum of line figures, reported to 2 decimals. No rounding to the
   rupee inside the returns. Invoice value = taxable + all tax, exact.
5. A printed invoice whose tax differs from the computed tax by more than Rs 1 per line is flagged.

## GSTR-3B mapping

| Table | JSON | What goes in |
|---|---|---|
| 3.1(a) | `sup_details.osup_det` | Outward supplies with rate > 0, invoices minus credit notes |
| 3.1(c) | `sup_details.osup_nil_exmp` | Outward nil-rated / exempt (rate 0) taxable value |
| 3.1(e) | `sup_details.osup_nongst` | Outward non-GST value |
| 3.2 | `inter_sup.unreg_details` | Inter-state supplies (rate > 0) to unregistered persons, by POS, net of credit notes |
| 4(A)(5) | `itc_elg.itc_avl[ty=OTH]` | Tax on purchases (rate > 0) that appear in GSTR-2B, minus credit notes received that appear in 2B. Includes blocked credit (per CBIC Circular 170/02/2022) |
| 4(B)(1) | `itc_elg.itc_rev[ty=RUL]` | Blocked credit under section 17(5) reversed |
| 4(C) | `itc_elg.itc_net` | 4(A) minus 4(B) |
| 5 | `inward_sup.isup_details` | Row `GST`: nil/exempt purchases; row `NONGST`: non-GST purchases. Each split inter/intra by supplier state |

Purchases that are **not** in GSTR-2B are not claimed this month. They are reported to the owner as
"ITC deferred" and are not in any return table. Purchases from a supplier whose GSTIN fails the check
digit are treated the same way and escalated.

## GSTR-1 mapping

* `b2b`: sales to a registered buyer (has a GSTIN), one entry per invoice, items grouped by rate.
* `b2cl`: inter-state sales to an unregistered buyer with invoice value above Rs 1,00,000.
* `b2cs`: all other sales to unregistered buyers, aggregated by supply type, POS and rate, net of B2C credit notes.
* `cdnr`: credit notes issued to registered buyers.
* `nil`: nil/exempt/non-GST outward value by supply type (`INTRB2B`, `INTRAB2B`, `INTRB2C`, `INTRAB2C`).
* `hsn`: HSN summary split into `hsn_b2b` and `hsn_b2c`, by HSN and rate, net of credit notes. The unit (UQC) is the
  one printed on the document, or the rate table's unit when it prints none (the POS register never does).
* Dates are `dd-mm-yyyy`; the period is `MMYYYY`.

## Paying the tax (set-off)

Net liability is not a table in our GSTR-3B JSON; it goes in `summary.json`. Credit is used in this fixed order
(section 49 and rule 88A; where the law allows a choice we always make the same one):

1. IGST credit: against IGST first. Then against CGST, up to the CGST liability not already covered by CGST's
   own credit, and the same for SGST. Any IGST credit still left goes against CGST, then SGST. (IGST credit must be
   used up before CGST/SGST credit; splitting it this way keeps CGST/SGST credit from being stranded.)
2. CGST credit: against CGST, then IGST. Never against SGST.
3. SGST credit: against SGST, then IGST. Never against CGST.
4. What is left of each liability is paid in cash. What is left of each credit is carried forward.

## Hard escalation rules

A human decides when: a supplier GSTIN fails its check digit; a payment over Rs 5,000 has no invoice; a
document looks like a duplicate; a document cannot be read with enough confidence; a printed tax figure is
off by more than Rs 1 per line (or, on a bill that prints tax only as totals, the grand total is off by more
than Rs 1 per line); a bill is dated outside the month; a payment's payee name does not match any bill but its
amount equals exactly one unpaid bill (the supplier may trade under another name); an item is outside the scope
above; or net liability moves more than 50% from last month (when last month is given).

A counter return in the POS register (a row with "Against Bill" filled) is a credit note issued to an
unregistered buyer. It reduces B2CS for its rate and place of supply, and its cash refund reduces that week's
cash deposit.
