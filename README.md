# Munshi

**An agent-run bookkeeping and GST firm for India's micro-businesses.** A shop owner uploads the month's
invoices, bank statement and GSTR-2B. Munshi reads every bill, reconciles the bank, computes GSTR-1 and
GSTR-3B in the official JSON shape, and asks a person only about the few items that need judgment. Every
figure it files can be re-checked independently with one command.

Homingo Hackathon Ed. 01 · Problem A2 "The full-stack AI firm" · Agents track.

**Demo video (3.5 min): [watch on Google Drive](https://drive.google.com/file/d/1EiMq_J_oUM8gwhR47HOYYZrSlzz6b1M-/view?usp=sharing)**

**Live demo: [munshi-one.vercel.app](https://munshi-one.vercel.app)**. Open a recorded sample month, or download the
demo month from the upload form, upload it as a zip, and compare Munshi's GSTR-3B with the answer key inside it.
The API runs on a free Render instance that sleeps when idle; if it takes too long to wake, the site falls back to a
recorded run of the same pipeline and says so.

> Munshi prepares returns for human sign-off. It does not file on the GST portal. All data in this
> repository is synthetic.

## The problem

Many of India's regular GST-registered micro-businesses (kirana stores, small online sellers, repair shops,
two-person service firms) must file GSTR-1 and GSTR-3B every month. Today they pay a consultant a monthly
retainer and wait days, do it themselves and miss credit or get rates wrong, or keep no proper books at all.
Traditional firms don't want these clients: the fee is small and the paperwork is a mess.

Munshi is the firm that takes them on. The routine work is done by agents; people decide only what needs a person.

## What happens to one month

![Munshi architecture](docs/architecture.svg)

```
 upload ──► Intake ──► Extraction ──► Categorisation ──► Reconciliation ──► [Human review] ──► Tax ──► QA ──► Deliverable
            classify    PDFs: text     HSN -> account     bank <-> invoices    only flagged       pure     critic   ledger, P&L,
            files,      layer + model  (rate table)       invoices <-> 2B      items, one click   code     checks   GSTR-1, GSTR-3B,
            duplicates  photos: vision bank narrations    splits, typos                                             owner note
```

| Agent | Job | Tools |
|---|---|---|
| Intake | Classify uploads, find byte-identical duplicates, note missing documents | File classifier |
| Extraction | Invoice fields from PDFs and photos | pdfplumber, Groq (text), Gemini (vision), label parser fallback |
| Categorisation | Account and HSN for each document; account for unmatched bank lines | Rate table, rules, Groq |
| Reconciliation | Bank vs invoices (fuzzy names, split payments), purchases vs GSTR-2B | rapidfuzz, subset matching |
| Tax | GSTR-1, GSTR-3B, set-off and cash payable | **Pure code** (integer paise), no model |
| QA / critic | Schema, cross-return consistency, tax-type, traceability, open items | JSON Schema, invariants |
| Deliverable | Ledger, bank reconciliation, P&L, returns, owner note | CSV/JSON writers, optional model rewording |

**Escalation rules** (see [docs/gst-rules.md](docs/gst-rules.md)): invalid supplier GSTIN; purchase missing from
GSTR-2B; payment over Rs 5,000 with no invoice; likely duplicate; unreadable document; printed tax off by more than
Rs 1 a line (or a wrong grand total); a bill dated outside the month; a payment whose payee name matches no bill
but whose amount equals exactly one unpaid bill; HSN outside our rate table; instruction-like text inside a document;
a large swing in liability vs last month; two independent reads of a bill's figures that disagree (a PDF's text
layer, GSTR-2B or a second model; see [docs/trust.md](docs/trust.md)); credit shown in GSTR-2B that the return does not claim (a wrong discard or a
misread bill number). Everything else closes on its own. A case cannot be finalised while a blocking item is open, and
it is marked "ready to file" only when nothing at all is open and the independent verifier passes.

**LLMs read and judge; code calculates.** The model may read an HSN code off an invoice; the rate always comes from
[data/hsn_rates.csv](data/hsn_rates.csv), built from the CBIC rate notifications as amended from 22 Sept 2025.

## Quick start (no API key needed)

```bash
make setup        # Python 3.11+ virtualenv and dependencies
make test         # all tests, in three tiers (each runs only if the one before passed):
                  #   make test-unit         each tool and agent alone
                  #   make test-integration  stages fed perfect inputs, golden cases, calculators vs each other
                  #   make test-e2e          whole pipeline, verifier tamper tests, API
make eval-stages  # score each agent alone, with perfect inputs from the answer keys
make eval         # run all 50 committed cases, verify each, score against the answer keys
make verify       # independently verify every filing produced by `make eval`
make run CASE=case-001-kirana && make verify CASE=case-001-kirana
```

With keys (free tiers), copy `.env.example` to `.env` and fill `GEMINI_API_KEY` and `GROQ_API_KEY`. Responses are
recorded under `recordings/`, so later runs (and CI) replay them without calling a model.

Web app: `make api` (FastAPI on :8000) and `make web` (Next.js on :3000), then "Try a sample month".
`make replay` re-records the sample months the site can play with no server, and `make kit` rebuilds the
downloadable demo month and its answer key. Deployment (Vercel for the site, Render for the API from
[render.yaml](render.yaml)) is described in [frontend/README.md](frontend/README.md).

## How a filing is verified

The rule: **the code that produces a filing never grades it.**

For the owner's side of this, in plain words: [docs/trust.md](docs/trust.md), **how an owner knows the filing is
right**. *"You don't have to trust us. Your bills, your bank and the government's own record all agree, and if we're
ever wrong, we pay."* Seven points, each marked as in the demo today or planned.

1. **Two independent calculators.** The pipeline's tax tool ([backend/munshi/tax.py](backend/munshi/tax.py), integer
   paise) and the reference calculator ([refcalc/](refcalc/), Decimal) implement [docs/gst-rules.md](docs/gst-rules.md)
   separately and share no code. A property test checks they agree on hundreds of random months.
2. **Five golden cases worked by hand** ([golden/](golden/)), each with its working in `WORKING.md`: intra-state B2C,
   B2B with a credit note, blocked credit + non-GST fuel + a purchase missing from 2B, a B2CL invoice and half-paisa
   rounding, and IGST credit spilling across heads. Both calculators match all five exactly.
3. **`make verify`** ([verifier/](verifier/)) re-checks any produced filing against its inputs, with no model and no
   pipeline code:
   GSTR-1/3B and ledger against JSON Schemas; both returns recomputed by the reference calculator to the paisa;
   every GSTIN's check digit; every ledger line traced to an uploaded file by SHA-256; credit only on documents in the
   uploaded GSTR-2B (or approved by a reviewer), and the reverse: every credit GSTR-2B shows is claimed unless a
   recorded decision left it out; GSTR-1 and GSTR-3B agreeing on outward supplies; no document counted twice; every
   uploaded invoice either in the ledger or discarded by a recorded decision.
4. **Answer keys.** The synthetic generator writes the true month first, computes the true returns with the reference
   calculator, and only then renders the messy documents. `make eval` scores the pipeline against those keys.

## Eval results

Testing goes from the parts to the whole. **Per stage** (`make eval-stages`), each agent gets perfect inputs from the
answer key, so any miss is that agent's own; see [evals/results/stages.md](evals/results/stages.md). **End to end**
(`make eval`), the agents run in sequence on the messy inputs, as a customer would use them.


From `make eval` on the 50 committed cases (30 normal months and 20 hard ones), in offline mode: no model calls,
so every photo goes to a person for keying. Full table: [evals/results/latest.md](evals/results/latest.md).

| Metric | All 50 | Normal 30 | Hard 20 |
|---|---|---|---|
| Returns exactly right (every GSTR-3B figure, every GSTR-1 invoice value and table total, tax payable) | 100% (50/50) | 30/30 | 20/20 |
| Returns identical to the answer key, field for field (also units, quantities, rates, dates and the HSN summary) | 100% (50/50) | 30/30 | 20/20 |
| `make verify` passes | 100% | 30/30 | 20/20 |
| Silent errors (a wrong figure or field nobody was asked about) | 0 | 0 | 0 |
| Planted problems escalated to a human | 100% (185/185) | 75/75 | 110/110 |
| Escalations not in the answer key | 0 | 0 | 0 |
| Bank matching precision / recall (after review) | 100% / 100% | | |
| Human touches per case (incl. keying photos) | 6.8 | 5.8 | 8.2 |
| Seconds per case | 0.23 | | |

In replay mode (CI's mode: the recorded answers of the live Gemini, Groq and OCR runs, which read some photos and
misread a few), the result is the same: 50/50 exact and identical field for field, no silent errors, 6.3 touches per
case. With live models on the first 20 normal months ([evals/results/live/latest.md](evals/results/live/latest.md),
run on 1 Dec, before the field-for-field check existed), 20/20 were exact with no silent errors, 4.6 touches per case
and 9.7 seconds per case. On the free tiers a busy model adds waits, so a live month on the web app can take a few
minutes. A model read whose
GSTIN is invalid or whose figures don't add up goes back to a person instead of into the books.

The hard months add problems the normal ones don't have: a bill whose printed tax is wrong (the business pays the
printed total, the supplier's GSTR-2B has the right one), last month's bill uploaded by mistake, goods returned at
the shop counter and refunded from the till, a supplier paid under a trade name that shares nothing with the name on
the bill, and two bills from one supplier for the same amount.

**Outside benchmark: real receipt photos.** We ran Munshi's photo reader on 30 receipts from CORD v2, a public
dataset of Indonesian shop receipts (CC BY 4.0) that we did not make. They are not GST invoices, so we score only
the fields the two share. The result splits sharply by reader path. When a vision model read the photo, the grand
total was right 7 times out of 7, allowing for "60.000" meaning sixty thousand. When the free vision models were
busy and the photo went through local OCR and a text model, it was right only 4 times out of 23, mostly because the
model returned no total at all. In Munshi, such a read fails its own checks and goes to a person, so a poor read
costs a human touch, not a wrong figure. But it means the local OCR fallback is a last resort, not a reader. Full
table: [evals/results/cord.md](evals/results/cord.md); `python -m evals.cord --n 30` replays it from the recordings.

**Read these numbers with care.** The digital invoices come from the generator's own two layouts, which the offline
parser was written for, so extraction accuracy here says little about real invoices. Every photo is keyed in by the
evaluation's stand-in reviewer (an "oracle" that answers from the answer key), and each of those counts as a human
touch. We wrote the handling for the hard problems after planting them, so the hard set shows the rules work as
designed, not how Munshi does on problems nobody anticipated. The 20 hard months have not been run with live models yet.

Cost: [docs/economics.md](docs/economics.md) estimates 10 to 15 minutes of reviewer time and no model cost per shop-month, against about Rs 1,000 a month for the cheapest filing-only service today (Rs 1,000 to 2,500 is typical for a small business). At Rs 499 a month with the books included, Munshi would cost half as much and still keep most of the fee.

## Data

* `cases/`: 50 synthetic business-months (4 archetypes: general store, online clothing seller, electronics and
  repair shop, small IT services firm): 30 normal (`case-*`, seed 2026) and 20 hard (`hard-*`, seed 2027),
  regenerated byte for byte with `make data`. Each has `inputs/` (what a customer
  would upload) and `answer_key/` (the true ledger, true returns, expected escalations, true bank matches).
* Planted mess: phone-photo invoices (blur, skew, compression), two invoice layouts, Indian and western number
  formatting, typos in bank narrations, split payments, byte-identical duplicates, a supplier GSTIN with a bad check
  digit, purchases missing from GSTR-2B, a payment with no invoice, credit notes, blocked credit, non-GST fuel, and a
  prompt-injection line inside an invoice. The hard set adds the five problems listed under Eval results.
* All names, addresses and GSTINs are generated (Faker, `en_IN`); GSTINs carry valid check digits on made-up PANs.

**How real data would connect:** bank feeds through the Account Aggregator framework; invoices from an email or
WhatsApp inbox; GSTR-2B download and return filing through a GST Suvidha Provider (GSP) API. The synthetic adapters
in this repo stand in for these.

## What the owner reads

Returns are for the tax department; the owner gets a short note in plain words. Every figure in it comes from the
tax tool and the P&L, never from a model. A model may reword the note, but the rewrite is thrown away unless it keeps
every number exactly and adds none (`backend/munshi/agents/deliverable.py`).

This is the note for the sample month (Hayer Electronics, electronics seed 101) after a reviewer keys in the one
unreadable photo (the decisions are shortened here). The GST figure matches the answer key to the paisa:

> **You owe Rs 133,941.04 in GST this month** (IGST 0.00, CGST 50,597.06, SGST 83,343.98).
> Input tax credit used: IGST 171,687.12, CGST 126,944.81, SGST 126,944.81.
>
> **Your month in numbers:** Sales Rs 3,108,432.08, expenses Rs 2,378,699.60, so **profit Rs 729,732.48** before
> stock changes and depreciation. These figures leave out GST you collect or claim back.
> Apart from stock and purchases, your biggest cost was rent at Rs 36,980.00.
>
> **Decisions made this month:** the unreadable bill was keyed in by hand; a WhatsApp copy of a bill was discarded;
> a Rs 13,017 payment with no bill was booked as a business purchase without GST credit.

When credit is held back because a supplier has not filed yet, or unused credit carries forward, the note says so
with the amount.

## Data protection

The live demo is for **synthetic data only**: it runs on free AI model tiers, and Google's free Gemini tier may use
inputs to improve its products. Full details in [docs/privacy.md](docs/privacy.md).

* **Nothing is kept.** No database: uploads live on the API's temporary disk (`/tmp` on Render's free plan) and are
  erased when it restarts. A finished case has a **Delete this case** button that erases its files at once.
* **Cases are private by link.** No endpoint lists cases; each upload gets a 128-bit random id.
* **Keys stay on the server.** Model API keys are set only in Render, never in the repo or the web app.
* **Documents are data, not instructions.** Instruction-like text in a bill is ignored and flagged to a person.
* **Production design** (not built yet): paid model tiers that do not train on customer data, storage in India,
  DPDP Act 2023 compliance, read-only bank data via Account Aggregator consent, filing through a GSP with the owner's
  OTP (never the portal password), per-case access with an audit log, encryption at rest, and raw images deleted
  after 90 days while books are kept as long as GST law requires.
* **Trust in the numbers:** every return can be re-checked independently with `make verify`.

## Scope

In: regular taxpayer, monthly returns, B2B and B2C, intra- and inter-state, nil/exempt and non-GST lines, credit
notes, ITC against GSTR-2B, blocked credit under section 17(5).
Out (escalated to a person, never guessed): composition, reverse charge, exports/SEZ, e-way bills, e-invoice IRN,
TDS/TCS, cess, amendments, interest and late fee, annual return, actual filing.

## Repository layout

```
backend/munshi/      pipeline: agents/, llm/ (router, Gemini, Groq, OCR, recordings), tax.py, pipeline.py, api.py
refcalc/             reference calculator (independent of the pipeline)
verifier/            `make verify`
datagen/             synthetic month generator with answer keys
evals/               eval harness and the oracle reviewer; results/
golden/              5 hand-worked cases
schemas/             JSON Schemas: GSTR-1, GSTR-3B, month ledger
data/                HSN rate table, state codes
docs/gst-rules.md    the rules both calculators implement
docs/privacy.md      how uploads are handled today and the production privacy design
docs/trust.md        how an owner knows the filing is right, in plain words
frontend/            Next.js + Tailwind web app
```

## Models, APIs, libraries, datasets and tools used

| Kind | What | Used for |
|---|---|---|
| Model | Gemini 3.8 Flash, falling back to Gemini 3.5 Flash when busy (Google Gemini API, free tier) | Reading photographed and scanned invoices; fallback for text steps |
| Model | gpt-oss-120b on Groq (free plan) | All text steps: invoice fields from PDF text, bank-line categories, owner note |
| Model | Qwen 3.8 27B on Groq (free plan) | Backup photo reader when Gemini is busy; backup text model when gpt-oss-120b hits its daily limit |
| Local OCR | Tesseract (`apt-get install tesseract-ocr`, via pytesseract) | Last-resort photo reader when every vision model is busy |
| Python | FastAPI, Uvicorn, Pydantic, httpx, pdfplumber, PyMuPDF, ReportLab, Pillow, jsonschema, RapidFuzz, Faker, openpyxl, pytest, Hypothesis | API, validation, documents, matching, synthetic data, tests |
| Web | Next.js, React, Tailwind CSS, TypeScript, GSAP, fflate | Upload page, case timeline, reviewer console, animations, opening zip uploads in the browser |
| Hosting | Vercel (web app), Render free plan (API) | Live demo |
| Reference | CBIC GST rate notifications; GSTN GSTR-1 / GSTR-3B / GSTR-2B JSON field names; the public GSTIN check-digit algorithm | Rate table, return formats, validation |
| AI coding tool | Claude | Coding assistant during development |

Photos go Gemini 3.8 Flash → Gemini 3.5 Flash → Qwen on Groq → local OCR + text model. A model that answers busy or fails is skipped for two minutes (a circuit breaker), so later requests go straight to the next one instead of waiting through its retries. If all are busy the request waits and retries (20s, then 60s) before a person is asked to key the document in. Every model call is logged with the provider and model that served it, and eval results are reported per model.

## Team

**The Fab Four:** Varun M (team captain), Ganesh Raman, Nanda Kishor, Siranjeevi K.
