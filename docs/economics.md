# What a month costs Munshi, and what it costs a shop today

All Munshi figures come from the committed eval results. The market prices come from two public pages, which
are cited. The minutes per human touch are our assumption, and they are labelled as one.

## Munshi, per business-month

| | Normal months (30) | Hard months (20) | Source |
|---|---|---|---|
| Machine time | 0.3 s offline; 9.7 s with live models | 0.3 s offline | [latest.md](../evals/results/latest.md), [live/latest.md](../evals/results/live/latest.md) |
| Model calls | about 13 (236 Groq + 27 Gemini over 20 months) | not measured live | [live/latest.md](../evals/results/live/latest.md) |
| Model cost | Rs 0 on the free tiers we use | Rs 0 | README, models table |
| Review decisions (one click each) | 2.4 | 5.3 | latest.json |
| Photos keyed in by a person (offline run) | 3.5 | 2.9 | latest.json |
| Photos keyed in by a person (live models) | 2.5 | not measured | [live/latest.md](../evals/results/live/latest.md) |

**Reviewer time.** This is an assumption, not a measurement: about 1 minute per one-click decision and about
3 minutes to key in a photographed bill. With live models, a normal month then needs about 2 × 1 + 2.5 × 3 ≈
**10 minutes** of a reviewer's time. A hard month needs about 5.3 + 2.9 × 3 ≈ **14 minutes**, using the offline
keying figure, which is the worse case. One reviewer working 6 focused hours a day could therefore close
roughly 25 to 35 shop-months a day.

## A shop today

Two public price pages:

* Tax Garden lists managed GSTR-1 and GSTR-3B filing at "Rs 1,250 to Rs 5,000 per month" for each return. Its
  retail-shop package is "Rs 2,100 per month" for up to 100 transactions. It also quotes ICAI's recommended scale
  for a CA (Feb 2020): from "Rs 2,000 per month" (Class C) to "Rs 4,000 per month" (Class A), plus a one-time fee.
  ([taxgarden.in](https://taxgarden.in/blog/gst-filing-cost-small-business-india-2026))
* Sleekbill, a billing-software vendor, says charges are "usually Rs 1,000" per return.
  ([sleekbill.in](https://sleekbill.in/gst-filing-charges/))
* IndiaFilings, one of the largest online filing services, sells monthly GSTR-1 and GSTR-3B filing at Rs 998 a
  month, and lists Rs 1,000 to Rs 2,500 a month as the usual range for a small business with 20 to 100 invoices.
  ([indiafilings.com](https://www.indiafilings.com/gst-return-filing/charges))

So the cheapest done-for-you filing costs about **Rs 1,000 a month**, and a small business more often pays
**Rs 1,000 to Rs 2,500** (a CA, Rs 2,000 to Rs 4,000). That price covers the two returns only: not reconciled
books, a bank reconciliation or a P&L, and the work often takes days.

## What this means

At about 10 to 15 minutes of reviewer time and no model cost at this scale, the cost of a month is mostly the
reviewer's time. Even at Rs 500 an hour, that comes to about Rs 100 to Rs 125 a month. So Munshi could charge
**Rs 499 a month**, half the cheapest filing-only service, include the books and the bank reconciliation, and
still keep about three quarters of the fee. Until we have real customers, these are
estimates. The two figures to confirm first are the minutes per touch and the share of photos the live models
read.
