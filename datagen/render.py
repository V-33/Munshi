"""Render the true month into messy inputs: invoice PDFs, phone 'photos', a POS register, a bank CSV, GSTR-2B."""
import csv
import io
import json
import random
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf as fitz
from PIL import Image, ImageEnhance, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab import rl_config

rl_config.invariant = 1  # no creation timestamp or random document id: the same seed gives the same bytes

from .world import STATES


def inr(x: Decimal, indian=True) -> str:
    """Format with commas; Indian grouping (1,06,200.00) or western (106,200.00)."""
    s = f"{abs(x):.2f}"
    whole, frac = s.split(".")
    if indian and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    elif not indian:
        whole = f"{int(whole):,}"
    return ("-" if x < 0 else "") + whole + "." + frac


def _state(code):
    return f"{STATES.get(code, code)} ({code})"


def _rate_txt(rate):
    return "Non-GST" if rate == "NONGST" else f"{rate}%"


def invoice_pdf(inv: dict, layout: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    y = H - 50
    seller, buyer = inv["seller"], inv["buyer"]
    d = date.fromisoformat(inv["date"])

    def text(x, s, size=9, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, s)

    if layout == "A":
        text(40, inv["title"], 14, True); y -= 22
        text(40, seller.name, 12, True); y -= 14
        text(40, seller.address); y -= 12
        text(40, f"GSTIN: {seller.gstin_printed}    State: {_state(seller.state_code)}"); y -= 22
        text(40, f"{inv['number_label']}: {inv['number']}"); text(330, f"Date: {d.strftime('%d/%m/%Y')}"); y -= 14
        if inv.get("original_number"):
            text(40, f"Against Invoice No: {inv['original_number']}"); y -= 14
        y -= 6
        text(40, "Bill To:", 9, True); y -= 12
        text(40, buyer.name); y -= 12
        if buyer.address:
            text(40, buyer.address); y -= 12
        text(40, f"Buyer GSTIN: {buyer.gstin or 'Unregistered'}"); y -= 12
        text(40, f"Place of Supply: {_state(inv['pos'])}"); y -= 22
        cols = [40, 58, 210, 255, 290, 320, 375, 440, 480, 520]
        heads = ["#", "Description", "HSN", "Qty", "Unit", "Rate", "Taxable", "GST%", "Tax", ""]
        for x, h in zip(cols, heads):
            text(x, h, 8, True)
        y -= 14
        for i, ln in enumerate(inv["lines"], 1):
            vals = [str(i), ln["description"][:28], ln["hsn"], f"{ln['qty']:g}", ln["uqc"], inr(ln["unit_price"], False),
                    inr(ln["taxable"], False), _rate_txt(ln["rate"]), inr(ln["igst"] + ln["cgst"] + ln["sgst"], False)]
            for x, v in zip(cols, vals):
                text(x, v, 8)
            y -= 13
        y -= 10
        t = inv["totals"]
        text(330, f"Taxable Total: {inr(t['taxable'], False)}"); y -= 12
        if t["igst"]:
            text(330, f"IGST: {inr(t['igst'], False)}"); y -= 12
        if t["cgst"]:
            text(330, f"CGST: {inr(t['cgst'], False)}"); y -= 12
            text(330, f"SGST: {inr(t['sgst'], False)}"); y -= 12
        text(330, f"Invoice Total: {inr(t['total'], False)}", 10, True); y -= 24
    else:
        text(40, seller.name.upper(), 15, True); y -= 16
        text(40, f"{seller.address}  |  GST No. {seller.gstin_printed}"); y -= 14
        text(40, inv["title"].title(), 10, True); y -= 20
        text(40, f"{'Bill No.' if inv['title'] == 'TAX INVOICE' else 'Note No.'} {inv['number']}")
        text(300, f"Dated {d.strftime('%d-%b-%Y')}"); y -= 14
        if inv.get("original_number"):
            text(40, f"Ref. Bill No. {inv['original_number']}"); y -= 14
        text(40, f"Buyer: {buyer.name}"); y -= 12
        text(40, f"Buyer GST No. {buyer.gstin or 'NA'}    State Code: {inv['pos']}"); y -= 22
        cols = [40, 62, 250, 305, 345, 420, 500]
        for x, h in zip(cols, ["Sl", "Particulars", "HSN/SAC", "Qty", "Price", "Amount", "Tax%"]):
            text(x, h, 8, True)
        y -= 14
        for i, ln in enumerate(inv["lines"], 1):
            vals = [str(i), ln["description"][:32], ln["hsn"], f"{ln['qty']:g}", inr(ln["unit_price"]),
                    inr(ln["taxable"]), _rate_txt(ln["rate"])]
            for x, v in zip(cols, vals):
                text(x, v, 8)
            y -= 13
        y -= 10
        t = inv["totals"]
        text(300, f"Sub Total {inr(t['taxable'])}"); y -= 12
        for rate, amt in sorted(t["by_rate"].items()):
            if t["igst"]:
                text(300, f"Add: IGST @ {rate}% {inr(amt['igst'])}"); y -= 12
            else:
                half = Decimal(rate) / 2
                text(300, f"Add: CGST @ {half:g}% {inr(amt['cgst'])}"); y -= 12
                text(300, f"Add: SGST @ {half:g}% {inr(amt['sgst'])}"); y -= 12
        text(300, f"Grand Total Rs. {inr(t['total'])}", 10, True); y -= 24
    if inv.get("notes"):
        c.setFont("Helvetica-Oblique", 7)
        for chunk in [inv["notes"][i:i + 110] for i in range(0, len(inv["notes"]), 110)]:
            c.drawString(40, y, chunk); y -= 10
    c.setFont("Helvetica", 7)
    c.drawString(40, 40, "Synthetic document generated for the Munshi evaluation set. Not a real invoice.")
    c.showPage()
    c.save()
    return buf.getvalue()


def photo_from_pdf(pdf_bytes: bytes, rng: random.Random) -> bytes:
    """Make a phone-photo-like JPEG: low resolution, slight rotation, blur, uneven light, compression."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pix = doc[0].get_pixmap(dpi=rng.choice([100, 115, 130]))
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    img = img.rotate(rng.uniform(-3, 3), expand=True, fillcolor=(rng.randint(150, 200),) * 3)
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.0)))
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.8, 1.05))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.75, 1.0))
    w, h = img.size
    img = img.crop((rng.randint(0, 12), rng.randint(0, 12), w - rng.randint(0, 12), h - rng.randint(0, 40)))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=rng.randint(45, 70))
    return out.getvalue()


def write_csv(path: Path, header: list[str], rows: list[list]):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def gstr2b_json(business_gstin: str, period: str, purchases: list[dict]) -> str:
    """A simulated GSTR-2B in the shape of the portal's JSON download (docdata.b2b / docdata.cdnr)."""
    y, m = period.split("-")
    b2b, cdnr = {}, {}
    for p in purchases:
        items = [{"num": i, "rt": float(r), "txval": float(a["taxable"]), "igst": float(a["igst"]),
                  "cgst": float(a["cgst"]), "sgst": float(a["sgst"]), "cess": 0.0}
                 for i, (r, a) in enumerate(sorted(p["totals"]["by_rate"].items()), 1)]
        dt = date.fromisoformat(p["date"]).strftime("%d-%m-%Y")
        if p["kind"] == "purchase_invoice":
            b2b.setdefault(p["seller"].gstin, {"ctin": p["seller"].gstin, "trdnm": p["seller"].name, "inv": []})["inv"].append(
                {"inum": p["number"], "typ": "R", "dt": dt, "val": float(p["totals"]["total"]), "pos": p["pos"],
                 "rev": "N", "itcavl": "Y", "rsn": "", "items": items})
        else:
            cdnr.setdefault(p["seller"].gstin, {"ctin": p["seller"].gstin, "trdnm": p["seller"].name, "nt": []})["nt"].append(
                {"ntnum": p["number"], "typ": "C", "dt": dt, "val": float(p["totals"]["total"]), "pos": p["pos"],
                 "rev": "N", "itcavl": "Y", "items": items})
    doc = {"data": {"gstin": business_gstin, "rtnprd": f"{m}{y}", "version": "synthetic-1",
                    "docdata": {"b2b": list(b2b.values()), "cdnr": list(cdnr.values())}}}
    return json.dumps(doc, indent=2)
