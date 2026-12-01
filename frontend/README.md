# Munshi web app

Next.js 14 (App Router) + Tailwind. Three screens:

- **Home** (`/`): start a sample month, or upload your own (invoices, bank CSV, sales register, GSTR-2B).
- **Case** (`/cases/[id]`): the eight pipeline steps as a stepper, the case timeline step by step, the review prompt,
  then the result: GST payable, downloads (GSTR-1/3B JSON, ledger, P&L, bank reconciliation, owner note, review log),
  the owner note and P&L inline, and a button that runs the independent verifier.
- **Reviewer console** (`/cases/[id]/review`): the queue of flagged items, the invoice photo (zoom, rotate) or the bank
  line beside the decision. For a document Munshi could not read, a typed entry form checks the GSTIN and looks up each
  HSN in the CBIC rate table while you type. Approve takes Munshi's suggestion; anything else is an explicit override.

## Live API or recorded runs

The app talks to the FastAPI backend at `NEXT_PUBLIC_API_URL`. It also ships **recorded runs** of sample months
(`public/replay/`), made by `make replay`, which drives the real API with the eval oracle's answers and saves every
response. A recorded run needs no server and no model keys, so a demo never stalls on a free-tier limit or a cold start.
Every figure a recording shows came from the real pipeline; the browser only steps through the saved stages.

| Setting | Behaviour |
|---|---|
| `NEXT_PUBLIC_API_URL` unset (deployed) | Recorded runs only; uploads are disabled with a note |
| `NEXT_PUBLIC_API_URL` set and reachable | "Close a sample month" runs live; uploads work |
| API set but asleep or down | The sample falls back to the recording; the header badge shows the API state |
| `NEXT_PUBLIC_MODE=replay` | Recorded runs even when an API is set (safe mode for recording the demo video) |

## Run locally

```bash
make api   # FastAPI on :8000 (repo root)
make web   # Next.js on :3000
```

## Deploy on Vercel (free plan)

1. On vercel.com, sign in with GitHub and choose **Add New → Project**, then import `V-33/Munshi`.
2. Set **Root Directory** to `frontend`. The framework preset is detected as Next.js; keep the default build settings.
3. Environment variables: none are needed for a recorded-runs deployment. When the API is up on Render, add
   `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com` and redeploy.
4. On Render, set `MUNSHI_CORS` to the Vercel URL (for example `https://munshi.vercel.app`) so the browser may call the API.
