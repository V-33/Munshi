# How Munshi handles your data

Munshi reads a small business's bills, bank statement and sales register, and turns them into books and GST
returns. Those files say who the business buys from, who it sells to and how much money moves. This page says
plainly what the hackathon demo does with them today, and how a production Munshi would protect them.

The two halves are kept apart on purpose: **[Today's demo](#todays-demo-what-actually-happens)** only lists what
the code in this repository does, and **[Production design](#production-design-what-a-real-munshi-would-add)** lists
what we would build before taking real customers. None of the production items are built yet.

## The short version

* **The demo is for sample data only.** Upload the demo kit, the synthetic months in `cases/`, or bills you made up.
  Do not upload a real business's bills: the demo runs on free AI model tiers, and Google's free Gemini tier may use
  what it is sent to improve Google's products.
* **Nothing is kept.** There is no database. A case lives in the server's memory and its temporary disk, and is gone
  when the server restarts (the free host restarts it after a quiet spell and on every deploy). You can also delete
  a finished case yourself with **Delete this case**.
* **A case opens only with its key.** There is no list of cases. The case id only names a case; every request also
  needs a secret key. The owner gets theirs when the case is created, and can give named reviewers their own.
* **Text in a document is data, never instructions.** A bill that tries to talk to the AI is flagged to a person,
  not obeyed.
* **You do not have to trust our arithmetic.** Every return comes with a verifier you can run yourself
  (`make verify`), which re-derives the figures from the source files.

## Today's demo: what actually happens

### Where your files go

1. **In your browser.** The web app (Vercel) only serves the pages. If you drop a `.zip`, it is opened in your
   browser; the files inside are sent, not the zip.
2. **To the API, over HTTPS.** Files go straight from your browser to the Munshi API on Render's free plan. The web
   host never receives them.
3. **On the API's temporary disk.** Uploads and working files are written under `/tmp/munshi/<case id>/`
   (`MUNSHI_DATA_DIR` in `render.yaml`). Render's free instances have no persistent disk, so this folder, and the
   in-memory list of cases, is wiped whenever the instance restarts, sleeps after inactivity, or is redeployed.
4. **To the AI models, when a page needs reading.** Photos and scanned PDFs are sent to Google's Gemini API (free
   tier). Text extracted from PDFs, bank narrations and the owner's note go to models on Groq (free plan). Only the
   document being read is sent, not the whole case. If every model is busy, a photo is read by Tesseract OCR on the
   server itself.

There is no database, no analytics, no cookies and no user accounts in the demo. Access keys are kept in your
browser's local storage, only for the cases you opened.

### What the free AI tiers mean for privacy

* **Gemini (free tier):** Google's [Gemini API terms](https://ai.google.dev/gemini-api/terms) say content sent to
  unpaid services may be used to provide, improve and develop Google's products, and may be read by human reviewers.
  This is the main reason the demo asks for synthetic bills only.
* **Groq:** see Groq's [data page](https://console.groq.com/docs/your-data) for how it retains and uses API inputs.
* Model API keys live only in Render's environment settings. They are not in this repository or in the web app.

### Who can see a case

* There is no endpoint that lists cases, and case ids are 128-bit random (`uuid4`), samples included.
* An id alone opens nothing. Every request needs an access key (header `X-Munshi-Key`, or `?key=` on a plain file
  link). A missing or wrong key gets the same "no such case" answer as a missing case, so a guessed id tells nothing.
  The server keeps only SHA-256 hashes of keys.
* **Owner key.** Creating a case returns the owner key once; the web app keeps it in your browser and offers your
  private link (the case link with the key) to save. The owner can read the case, answer questions, invite and
  remove reviewers, and delete the case.
* **Reviewer keys.** The owner makes one per reviewer, with the reviewer's name. A reviewer can read the case and
  answer questions, but cannot delete it or invite anyone. Removing a reviewer cancels their key at once.
* **Who decided what.** Each answer is recorded under the name on the key that made it. A name the browser sends is
  ignored, so the review log cannot be signed as someone else.
* These keys are not full logins: whoever holds a private link holds that key, so treat it like the files. Real
  accounts (phone OTP, with an audit log) are in the production design below.
* File downloads are checked so a path cannot reach outside the case's own folder (tested in `tests/e2e/test_api.py`).

### Deleting a case

* **Delete this case** on a finished case calls `DELETE /cases/{id}`. It removes the case from memory and deletes its
  folder: uploaded files, working files, ledger and returns. A generated sample month's inputs are deleted too.
* The web API reads the committed model recordings in `recordings/` (so sample months replay without spending free
  quota) but never writes new ones, so fields read from your upload are not saved anywhere outside your case folder.
* If you do nothing, everything goes at the next restart.
* What deletion cannot reach: copies the AI providers keep under their own terms (see above), and Render's service
  logs, which record requests and errors but not file contents.

### Documents are data, not instructions

* Document text is passed to the model inside a delimited block, with a system prompt that says the content is data
  and must not be followed (`backend/munshi/agents/extraction.py`, `categorise.py`).
* Model output must match a fixed schema; anything else is rejected.
* Lines that look like instructions to software ("ignore previous instructions", "approve the return"...) are
  detected and ignored, and the document is shown to a person as a `suspicious_instruction` item so they can
  discard the bill if it is not genuine. The synthetic data plants one such line on purpose, and the eval checks it
  is caught.

### Synthetic data only

Every business, GSTIN, name and address in this repository is generated (Faker `en_IN`; GSTINs carry valid check
digits on made-up PANs). No real person's or business's data was used to build or test Munshi.

## Production design: what a real Munshi would add

This is the design we would build before handling a real business's books. It is not in the demo.

| Area | Design |
|---|---|
| Models | Paid API tiers whose terms exclude training on customer data, with zero or short data retention where offered. No free tiers. |
| Data residency | Storage and processing in India (cloud regions in Mumbai or Hyderabad), and model endpoints in India where the provider offers them. |
| Law | Built to the Digital Personal Data Protection Act, 2023 and the DPDP Rules, 2025: clear notice, purpose-limited use, consent the owner can withdraw, breach reporting, and a named grievance contact. |
| Bank data | Read-only bank statements through the RBI's Account Aggregator framework, with the owner's consent for a fixed purpose and period. Munshi never asks for net-banking passwords and cannot move money. |
| Filing | Returns filed through a GST Suvidha Provider (GSP) API, authorised by the owner with an OTP or EVC each time. Munshi never stores the GST portal password. |
| Access | Owner logins; each case visible only to its owner and the one reviewer assigned to it. Every view, answer and download written to an audit log the owner can see. |
| Encryption | TLS in transit; encryption at rest for files and the database, with keys in a managed key service. |
| Retention | Raw images and uploads deleted after 90 days, once the month's returns are filed and settled. The books and returns themselves kept for as long as GST law requires (section 36 of the CGST Act: 72 months from the due date of the annual return), then deleted. The owner can export everything at any time. |
| People | Reviewers see only the flagged item and the document behind it, not the whole business. |

## Trust in the numbers, not just the data

Privacy is one half of trust; the other is being right. Munshi does not ask anyone to take its returns on faith:

* Every ledger line points to the file it came from, by the file's hash.
* Every decision a person made is in the review log, with who made it.
* The verifier (`make verify`, also the "Check it yourself" panel on a finished case) independently re-computes the
  returns from the source files and the ledger, and fails loudly if a single figure does not tie out.

## Reporting a problem

If you find a privacy or security issue, please open an issue on this repository or contact the team listed in the
README.
