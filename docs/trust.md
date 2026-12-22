# How an owner knows the filing is right

> **You don't have to trust us. Your bills, your bank and the government's own record all agree, and if we're
> ever wrong, we pay.**

A shop owner cannot check a GSTR-3B line by line, and should not have to. So Munshi does not ask to be trusted. It
shows that the return agrees with three things the owner already trusts: their own bills, their own bank
statement, and the government's own record of what their suppliers filed.

Each point below says plainly whether it is **in the demo today** or **planned**.

## 1. Every figure points to its bill

*In the demo today.* Every line in the ledger records which uploaded file it came from and that file's SHA-256
fingerprint. The verifier recomputes each fingerprint, so if a file were swapped or edited after reading, the check
fails (`every ledger document traces to an uploaded file (hash checked)`). On a finished case, the documents table
links each bill number to the file itself, and `ledger.csv` has a Source column for every line.

*Planned:* clicking a figure in the return itself (say, the CGST total) to list the bills behind it. Today you
go from bill to ledger, not from return figure to bill.

A fingerprint proves which file a figure came from, not that it was read correctly. So no figure a model read
reaches a return on one read alone:

* A digital PDF: every amount and the bill number the model returned must be printed in the PDF's own text layer.
* A photo or scan: GSTR-2B confirms it when the supplier filed the same bill for the same amount (within Rs 1).
  Otherwise a second, different model reads the figures again.
* If the two reads disagree, the bill goes to a person to key in from the original. If no second reader is
  available, a person is asked to check the figures, and the month is not "ready to file" until they do.

The documents table shows, for each bill, who confirmed its figures ("checked by pdf text", "checked by GSTR-2B",
or the second model), or "read once".

## 2. Count it yourself

*In the demo today.* Every bill you uploaded ends up in exactly one of two places: in the books, or set aside by a
decision written in the review log (for example "WhatsApp copy of purchase_03, discarded"). None is counted twice.
The verifier checks both (`every uploaded invoice is in the ledger or was discarded by a reviewer`,
`no document is counted twice`). So the owner's question "did you miss any of my bills?" has a yes-or-no answer.

## 3. It matches your bank

*In the demo today.* Munshi matches the bank statement to the bills: payments to purchase bills, receipts to sales.
The case page shows how many bank lines matched. A payment with no bill is never quietly booked: a person is asked
what it was. The full match is in `bank_reconciliation.csv`.

*Note:* the verifier does not yet re-check the bank match independently; it is shown, not proven.

## 4. The government's own record agrees

*In the demo today.* Input tax credit is claimed only on bills that appear in your GSTR-2B, the statement the GST
portal builds from what your suppliers filed. A bill missing from 2B is held back and shown as "waiting for your
supplier", not claimed. The verifier checks this (`credit claimed only on documents in GSTR-2B (or approved by a
reviewer)`).

It also checks the other way round. Every credit your GSTR-2B shows must be claimed, unless a person decided to
leave it out (`credit shown in GSTR-2B is claimed, or a reviewer chose to leave it out`). Otherwise a bill discarded
by mistake, or a bill number misread so it no longer matches 2B, would quietly cost you credit while every other
check passed. Munshi asks about each such credit, with the amount, before the month can close, and a question that
can drop a bill in 2B (for example "discard this bill") says how much credit that gives up.

*Planned:* the GST portal also auto-drafts a GSTR-3B for every business. Munshi would fetch that draft through a GST
Suvidha Provider and show it beside its own figure; when they differ, it explains each difference. Today the owner
can compare the two by hand on the portal.

## 5. Checked twice, by code that shares nothing

*In the demo today.* The returns are worked out by the pipeline's tax tool (whole paise), then worked out again by a
separate reference calculator (decimal arithmetic) that shares no code with it. The verifier insists they agree to
the paisa. Rates come from a table of CBIC rate notifications (`data/hsn_rates.csv`, each row citing its
notification), not from a model. Five months were also worked out by hand (`golden/`), and both calculators match
all five. Run `make verify`, or press "Check it yourself" on a finished case.

## 6. It asks instead of guessing

*In the demo today.* When something needs judgment (an unreadable photo, a payment with no bill, a supplier GSTIN
that fails its check digit, a bill from another month), Munshi stops and asks a person, and records who answered.
Everything else closes on its own. Munshi prepares the returns; it does not file them. A person signs off first.

## 7. If we're wrong, we pay

*Proposed business policy, not in the demo.* If a return Munshi prepared is wrong because of Munshi's mistake, Munshi
pays the resulting interest and late fee. Points 1 to 6 are what make that promise affordable to give: errors are
caught before filing, not after.

## In one line for the owner

Your bills, your bank and the government's own record all agree with the return, two separate calculators agree with
each other, a person looked at everything unusual, and if we're ever wrong, we pay.
