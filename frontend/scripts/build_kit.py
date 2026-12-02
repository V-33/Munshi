"""Build the downloadable demo kit: one synthetic business-month as the files a shop owner would upload.

    make kit     (from the repo root)

Writes frontend/public/demo-kit/munshi-demo-month.zip and kit.json (the business details for the upload form).
The zip holds the inputs (invoice PDFs and photos, bank statement, sales register, GSTR-2B), the generator's
answer key in a separate folder (never uploaded), and a short README. Print one invoice and photograph it with a
phone to show a real photo being read.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from datagen.generate import write_case  # noqa: E402

PERIOD_NAMES = {"01": "January", "02": "February", "03": "March", "04": "April", "05": "May", "06": "June", "07": "July",
                "08": "August", "09": "September", "10": "October", "11": "November", "12": "December"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archetype", default="electronics")
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--hard", action="store_true")
    args = ap.parse_args()

    out = ROOT / "frontend" / "public" / "demo-kit"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = write_case(Path(tmp), "demo-kit", args.seed, args.archetype, hard=args.hard)
        biz = json.loads((root / "inputs" / "business.json").read_text())
        s = json.loads((root / "answer_key" / "summary.json").read_text())
        y, m = biz["period"].split("-")
        readme = f"""Munshi demo month (synthetic data, not a real business)

Business name : {biz['name']}
GSTIN         : {biz['gstin']}
Month         : {PERIOD_NAMES[m]} {y}

How to use
1. On the Munshi home page, under "Upload your own month", click "Use the demo kit's details" (or type the three
   values above).
2. Drop this whole zip onto the upload box, or unzip it and drop the files from the "upload" folder.
3. For a real photo: print one of upload/invoices/*.pdf, take a phone photo of it, and add the photo too.

What the answer key says (computed by the independent reference calculator before any document was written)
GST to pay in cash : Rs {s['cash_payable_total']:,.2f}
  IGST {s['cash_payable']['igst']:,.2f}  CGST {s['cash_payable']['cgst']:,.2f}  SGST {s['cash_payable']['sgst']:,.2f}

The answer_key folder is for checking Munshi's result afterwards. Do not upload it.
"""
        zpath = out / "munshi-demo-month.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("README.txt", readme)
            for p in sorted((root / "inputs").rglob("*")):
                if p.is_file() and p.name != "business.json":
                    z.write(p, "upload/" + p.relative_to(root / "inputs").as_posix())
            for name in ("gstr1.json", "gstr3b.json", "summary.json", "escalations.json"):
                z.write(root / "answer_key" / name, f"answer_key/{name}")
        (out / "kit.json").write_text(json.dumps({"name": biz["name"], "gstin": biz["gstin"], "period": biz["period"],
                                                  "business_type": biz.get("business_type", ""),
                                                  "expected_cash_payable": s["cash_payable_total"]}, indent=1))
    print(f"wrote {zpath.relative_to(ROOT)} ({zpath.stat().st_size // 1024} KB) for {biz['name']} {biz['gstin']}")


if __name__ == "__main__":
    main()
