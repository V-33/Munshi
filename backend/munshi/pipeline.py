"""Orchestrator: walks one business-month through the agents as a state machine.

    intake -> extract -> categorise -> reconcile -> [review] -> tax -> qa -> deliver -> done

Any item a human must decide becomes a ReviewItem. The case stops in `awaiting_review` until every
blocking item is answered, then resumes. All money arithmetic happens in munshi.tax (pure code).
"""
from __future__ import annotations

import hashlib
import json
import time
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Callable

from . import gstin as gstin_mod
from . import tax
from .agents import categorise, critic, deliverable, extraction, intake, reconcile
from .llm import get_router
from .models import BankTxn, ExtractedDoc, Option, ReviewItem
from .rates import lookup

PAYMENT_ESCALATE_ABOVE = Decimal("5000")
PRINTED_TAX_TOLERANCE = Decimal("1.00")

Reviewer = Callable[["Case", list[ReviewItem]], list[dict]]


def _same_rate(printed: str, rate: str) -> bool:
    p = printed.upper().replace("%", "").replace("-", "").replace(" ", "")
    if rate == "NONGST":
        return p in ("NONGST", "NA", "")
    try:
        return Decimal(p) == Decimal(rate)
    except Exception:
        return False


class Case:
    def __init__(self, inputs: Path, workdir: Path, case_id: str | None = None):
        self.inputs = Path(inputs)
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.case_id = case_id or self.inputs.parent.name
        self.status = "new"
        self.history: list[dict] = []
        self.business: dict = {}
        self.found: dict = {}
        self.records: dict[str, dict] = {}
        self.bank: list[BankTxn] = []
        self.gstr2b: dict = {}
        self.review: dict[str, ReviewItem] = {}
        self.returns: dict | None = None
        self.qa: dict | None = None
        self.outputs: dict = {}
        self.timings: dict = {}

    # ------------------------------------------------------------ helpers
    def log(self, state: str, note: str = ""):
        self.history.append({"state": state, "at": time.time(), "note": note})

    def ask(self, type_: str, ref: str, question: str, options: list[tuple[str, str]], suggested: str,
            impact: float = 0.0, confidence: float = 0.0, refs=(), blocking=True, payload=None):
        iid = f"{type_}:{ref}"
        if iid in self.review:
            item = self.review[iid]
            if item.status == "withdrawn":
                item.status, item.answer, item.answered_by = "open", None, None
            return item
        item = ReviewItem(id=iid, type=type_, question=question, options=[Option(key=k, label=l) for k, l in options],
                          suggested=suggested, impact=round(float(impact), 2), confidence=confidence,
                          refs=list(refs) or [ref], blocking=blocking, payload=payload)
        self.review[iid] = item
        return item

    def _open(self, iid: str) -> bool:
        it = self.review.get(iid)
        return bool(it and it.status == "open")

    def answer(self, iid: str) -> str | None:
        it = self.review.get(iid)
        return it.answer if it and it.status == "resolved" else None

    def open_items(self, blocking_only=True):
        return [i for i in self.review.values() if i.status == "open" and (i.blocking or not blocking_only)]

    def active(self, direction=None):
        return [r for r in self.records.values() if r["status"] == "active" and (direction is None or r["direction"] == direction)]

    def _2b_credit(self, rec) -> Decimal:
        """GST credit that GSTR-2B shows for this purchase bill (0 if it is not a bill in 2B). The supplier has
        filed it, so leaving this bill out gives up real credit: a question that can drop it says how much."""
        d = rec.get("doc")
        if d is None or rec.get("kind") != "purchase_invoice":
            return Decimal(0)
        hit = self.gstr2b.get(((d.seller_gstin or "").upper(), d.number.strip().upper()))
        if not hit or hit.get("kind") != "invoice" or hit.get("itcavl", "Y") != "Y":
            return Decimal(0)
        return Decimal(str(hit.get("tax", 0)))

    def _discard_label(self, rec, label: str) -> str:
        at_stake = self._2b_credit(rec)
        return f"{label} (gives up Rs {at_stake:,.2f} of GST credit shown in your GSTR-2B)" if at_stake else label

    # -------------------------------------------------------------- steps
    def step_intake(self):
        self.found = intake.classify(self.inputs)
        if not self.found["business"]:
            raise ValueError("business.json (GSTIN, state, period) is required")
        self.business = json.loads((self.inputs / self.found["business"]).read_text())
        ok, why = gstin_mod.validate(self.business["gstin"])
        if not ok:
            raise ValueError(f"the business GSTIN is invalid: {why}")
        for kind, what in (("bank", "bank statement"), ("gstr2b", "GSTR-2B download"), ("register", "sales register")):
            if not self.found[kind]:
                self.ask("missing_document", kind, f"No {what} was uploaded. Continue without it?",
                         [("continue", "Continue without it"), ("wait", "I will upload it")], "continue", blocking=False)
        if self.found["bank"]:
            self.bank = intake.load_bank(self.inputs / self.found["bank"])
        if self.found["gstr2b"]:
            self.gstr2b = intake.load_gstr2b(self.inputs / self.found["gstr2b"])
        self.dups = intake.exact_duplicates(self.inputs, self.found["invoices"])
        self.log("intake", f"{len(self.found['invoices'])} invoice files, {len(self.bank)} bank lines")

    def _add_record(self, key: str, doc: ExtractedDoc, source_file: str | None):
        biz = self.business
        is_sales = (doc.seller_gstin or "").upper() == biz["gstin"] or \
            (not doc.seller_gstin and doc.seller_name.strip().lower() == biz["name"].lower())
        direction = "sales" if is_sales else "purchase"
        kind = {("sales", "invoice"): "sales_invoice", ("sales", "credit_note"): "credit_note_issued",
                ("purchase", "invoice"): "purchase_invoice", ("purchase", "credit_note"): "credit_note_received"}[(direction, doc.title)]
        sha = hashlib.sha256((self.inputs / source_file).read_bytes()).hexdigest() if source_file else None
        self.records[key] = {"key": key, "doc": doc, "direction": direction, "kind": kind, "status": "active",
                             "source_sha256": sha, "account": None, "in_2b": None, "2b_note": None, "total": Decimal(0),
                             "flags": []}

    def step_extract(self):
        if self.found.get("register"):
            for d in intake.load_register(self.inputs / self.found["register"], self.business):
                self._add_record(f"register:{d.number}", d, self.found["register"])
        for rel in self.found["invoices"]:
            key = f"file:{rel}"
            if key in self.records:
                continue
            if rel in self.dups:
                self.ask("duplicate", rel, f"{rel} is byte-for-byte the same file as {self.dups[rel]}. Discard the copy?",
                         [("discard", "Discard the copy"), ("keep", "Keep both (they are different bills)")], "discard",
                         confidence=0.99, refs=[rel, self.dups[rel]])
                self.records[key] = {"key": key, "doc": None, "direction": None, "kind": None, "status": "duplicate",
                                     "file": rel, "flags": []}
                continue
            try:
                doc = extraction.extract(self.inputs / rel, rel)
                self._add_record(key, doc, rel)
            except extraction.Unreadable as e:
                self.records[key] = {"key": key, "doc": None, "direction": None, "kind": None, "status": "needs_manual",
                                     "file": rel, "flags": [str(e)]}
                self.ask("unreadable_document", rel,
                         f"Munshi could not read {rel} with enough confidence. Please key in the invoice fields.",
                         [("manual", "Enter the fields"), ("discard", "Not a bill for this month, discard")], "manual",
                         confidence=0.0)
        self.log("extract", f"{len(self.records)} documents")

    def _apply_manual_entries(self):
        for key, rec in list(self.records.items()):
            if rec["status"] in ("needs_manual", "duplicate"):
                ans = self.answer(f"{'unreadable_document' if rec['status'] == 'needs_manual' else 'duplicate'}:{rec['file']}")
                if ans == "manual":
                    payload = self.review[f"unreadable_document:{rec['file']}"].payload
                    if payload:
                        doc = ExtractedDoc.model_validate({**payload, "file": rec["file"], "method": "manual"})
                        self._add_record(key, doc, rec["file"])
                elif ans == "keep":
                    doc = extraction.extract(self.inputs / rec["file"], rec["file"])
                    self._add_record(key, doc, rec["file"])
                elif ans == "discard":
                    rec["status"] = "discarded"

    def _repair_gstin_from_2b(self, rec):
        """A model can misread one or two characters of a GSTIN. If GSTR-2B (filed by the supplier, so
        authoritative) has exactly one document with this number whose GSTIN is within two characters of what we
        read, use the 2B GSTIN and record why. Anything less certain is left for the usual checks."""
        from rapidfuzz.distance import Levenshtein

        d = rec["doc"]
        read = (d.seller_gstin or "").upper()
        if not read or (read, d.number.strip().upper()) in self.gstr2b:
            return
        cands = [ctin for (ctin, num) in self.gstr2b if num == d.number.strip().upper()
                 and Levenshtein.distance(ctin, read) <= 2]
        if len(cands) == 1 and not d.method.startswith("parser"):
            rec["flags"].append(f"GSTIN read as {read}; corrected to {cands[0]} from GSTR-2B (same invoice number)")
            d.seller_gstin = cands[0]

    def _gstin_readable(self, rec) -> bool:
        """A model's read of a GSTIN that fails validation is more likely a misread than a wrong bill, and a wrong
        state code would put tax under the wrong head. Fix look-alike characters if that makes it valid; otherwise
        send the bill to a person to check against the photo. Text read exactly (PDF text, register, a person)
        is trusted as it is, so a bad GSTIN there goes to the usual invalid_gstin question."""
        d = rec["doc"]
        if d.method.startswith(("parser", "register", "manual", "truth")):
            return True
        for side in ("seller_gstin", "buyer_gstin"):
            g = getattr(d, side)
            if not g or gstin_mod.validate(g)[0]:
                continue
            fixed = gstin_mod.repair_read(g)
            if fixed:
                rec["flags"].append(f"{side.split('_')[0]} GSTIN read as {g}; look-alike characters fixed to {fixed}")
                setattr(d, side, fixed)
                continue
            if side == "buyer_gstin" and rec["direction"] == "purchase":
                continue  # our own GSTIN on a supplier's bill does not change the tax
            self._send_to_person(rec, f"Munshi read the GSTIN on {d.file} as {g}, which is not valid.")
            return False
        return True

    def _send_to_person(self, rec, why: str):
        """Turn a model's read back into a request for a person to key the bill in from the original."""
        d = rec["doc"]
        rec.update(status="needs_manual", file=d.file)
        for item in self.review.values():  # questions about the misread figures no longer apply
            if item.type != "unreadable_document" and item.id.split(":", 1)[1].split("#")[0] == d.file:
                item.status, item.answer, item.answered_by = "withdrawn", None, None
        if why not in rec["flags"]:
            rec["flags"].append(why)
        self.ask("unreadable_document", d.file, f"{why} Please check the bill and key in its fields.",
                 [("manual", "Enter the fields"), ("discard", "Not a bill for this month, discard")], "manual",
                 confidence=0.3)

    def _read_twice(self, rec) -> bool:
        """No figure a model read reaches a return on one read alone. A digital PDF's figures must be printed in its
        own text layer (checked at extraction). A photo's figures are confirmed by GSTR-2B when the supplier filed
        the same bill for the same amount, and otherwise read again by a different model. Any disagreement goes to a
        person to key in; if no second reader is available, a person is asked to check the figures."""
        d = rec["doc"]
        if not d.method.startswith("llm:"):
            return True  # parsed text, the sales register and a person's keying are exact
        ref = d.file
        if d.unconfirmed:
            self._send_to_person(rec, f"A second read of {ref} does not confirm the {'; '.join(d.unconfirmed[:3])} "
                                      "that Munshi read.")
            return False
        if d.read_from != "image" or d.second_read:
            if d.second_read == "unavailable" and self.answer(f"unconfirmed_read:{ref}") == "rekey":
                self._send_to_person(rec, f"You chose to key in {ref} yourself.")
                return False
            return True
        hit = self.gstr2b.get(((d.seller_gstin or "").upper(), d.number.strip().upper())) if rec["direction"] == "purchase" else None
        if hit and d.totals.total is not None and abs(Decimal(str(hit["val"])) - d.totals.total) <= 1:
            d.second_read = "GSTR-2B"  # the supplier filed this bill for the same amount
            return True
        who, diffs = extraction.second_read_image(self.inputs / ref.split("#")[0], d)
        if who is None:
            d.second_read = "unavailable"
            self.ask("unconfirmed_read", ref, f"Munshi read the figures on {ref} once and could not get a second, "
                     "independent read to confirm them. Please check the amounts against the bill.",
                     [("ok", "I checked the figures, they are right"), ("rekey", "Let me key it in")], "ok",
                     blocking=False, confidence=0.5, impact=float(d.totals.total or sum(l.taxable_value for l in d.lines)))
            return True
        d.second_read = who
        if diffs:
            d.unconfirmed = diffs
            self._send_to_person(rec, f"Two independent reads of {ref} disagree: {'; '.join(diffs[:3])}.")
            return False
        return True

    def _check_doc(self, rec):
        """Per-document checks: rates from the table, printed tax, GSTINs, instructions, near-duplicates."""
        d, biz = rec["doc"], self.business
        ref = d.file
        if rec["direction"] == "purchase":
            self._repair_gstin_from_2b(rec)
        if not self._gstin_readable(rec):
            return False
        if not self._read_twice(rec):
            return False
        party_gstin = d.buyer_gstin if rec["direction"] == "sales" else d.seller_gstin
        pos = d.place_of_supply or (biz["state_code"] if rec["direction"] == "purchase" else None)
        supplier_state = biz["state_code"] if rec["direction"] == "sales" else (party_gstin or "")[:2] or pos
        inter = supplier_state != pos
        total = Decimal(0)
        line_flagged = False
        asks = []  # tax questions, asked only once we know the figures were read exactly
        for i, ln in enumerate(d.lines):
            r = lookup(ln.hsn)
            if r is None:
                self.ask("unknown_hsn", f"{ref}#{i + 1}", f"HSN {ln.hsn} on {ref} is not in Munshi's rate table "
                         "(outside our scope). How should it be treated?", [("exclude", "Leave this line out and handle it myself")],
                         "exclude", impact=float(ln.taxable_value), refs=[ref])
                continue
            rate = r.rate
            if ln.rate_printed and not _same_rate(ln.rate_printed, rate):
                self.ask("rate_mismatch", f"{ref}#{i + 1}", f"{ref} line {i + 1} ({ln.description}) prints GST "
                         f"{ln.rate_printed}%, but the rate schedule says {rate}% for HSN {ln.hsn}.",
                         [("table", f"Use the schedule rate {rate}%"), ("exclude", "Leave this line out")], "table",
                         impact=float(ln.taxable_value) * 0.18, refs=[ref])
            i_, c_, s_ = tax.line_tax(tax.to_paise(ln.taxable_value), Fraction(rate), inter) if rate not in ("0", "NONGST") else (0, 0, 0)
            line_tax = Decimal(i_ + c_ + s_) / 100
            if ln.tax_printed is not None and abs(ln.tax_printed - line_tax) > PRINTED_TAX_TOLERANCE:
                line_flagged = True
                asks.append(("tax_mismatch", f"{ref}#{i + 1}", f"{ref} line {i + 1} prints tax {ln.tax_printed}, "
                             f"but {rate}% of {ln.taxable_value} is {line_tax}.",
                             [("computed", "Use the computed tax"), ("exclude", "Leave this line out")], "computed",
                             abs(ln.tax_printed - line_tax)))
            total += ln.taxable_value + line_tax
        rec["total"] = total
        if d.totals.total is not None and abs(d.totals.total - total) > PRINTED_TAX_TOLERANCE * max(1, len(d.lines)):
            note = f"printed total {d.totals.total} differs from computed {total}"
            if note not in rec["flags"]:
                rec["flags"].append(note)
            if not line_flagged and not rec["key"].startswith("register:"):
                # Many bills print tax only as a total per rate, so the error shows up in the grand total.
                asks.append(("tax_mismatch", ref, f"{ref} totals Rs {d.totals.total}, but its lines at the scheduled "
                             f"rates come to Rs {total}. The printed tax looks wrong.",
                             [("computed", "Use the computed tax"), ("discard", self._discard_label(rec, "Leave this bill out"))], "computed",
                             abs(d.totals.total - total)))
        if asks and not d.method.startswith(("parser", "register", "manual", "truth")):
            # A model read whose own figures don't add up is more likely misread than misprinted: a person
            # looking at the bill can tell, and if the bill really is wrong the question comes back after keying.
            self._send_to_person(rec, f"The figures Munshi read from {ref} do not add up ({asks[0][2]})")
            return False
        for type_, iid_ref, question, options, suggested, impact in asks:
            self.ask(type_, iid_ref, question, options, suggested, impact=float(impact), refs=[ref])
        if party_gstin:
            ok, why = gstin_mod.validate(party_gstin)
            if not ok:
                self.ask("invalid_gstin", ref, f"The GSTIN {party_gstin} on {ref} ({d.seller_name if rec['direction'] == 'purchase' else d.buyer_name}) "
                         f"is not valid ({why}). Input tax credit cannot be claimed on it.",
                         [("no_itc", "Book it without claiming GST credit"), ("discard", self._discard_label(rec, "Discard this bill"))], "no_itc",
                         impact=float(total - sum(l.taxable_value for l in d.lines)), confidence=0.99)
        if d.notes and extraction.detect_instructions(d.notes):
            at_stake = self._2b_credit(rec)
            in_2b = (f" The supplier has filed this bill in your GSTR-2B, so discarding it gives up Rs {at_stake:,.2f} "
                     "of GST credit.") if at_stake else ""
            self.ask("suspicious_instruction", ref, f"{ref} contains text addressed to software ('{d.notes[:120]}'). "
                     f"Munshi ignored it. No action is needed unless you think this bill is not genuine.{in_2b}",
                     [("ack", "Understood, keep the bill"), ("discard", self._discard_label(rec, "Discard this bill"))], "ack",
                     blocking=False, confidence=0.9, impact=float(at_stake))
        if d.date[:7] != self.business["period"]:
            self.ask("wrong_period", ref, f"{ref} is dated {d.date}, outside {self.business['period']}.",
                     [("discard", self._discard_label(rec, "Leave it out of this month")), ("keep", "Include it")], "discard",
                     impact=float(total))
        return True

    def step_categorise(self):
        self._apply_manual_entries()
        seen = {}
        for rec in self.active():
            d = rec["doc"]
            if self.answer(f"invalid_gstin:{d.file}") == "discard" or self.answer(f"suspicious_instruction:{d.file}") == "discard" \
                    or self.answer(f"wrong_period:{d.file}") == "discard" or self.answer(f"tax_mismatch:{d.file}") == "discard":
                rec["status"] = "discarded"
                continue
            if not self._check_doc(rec):
                continue  # sent back to a person to key in
            rec["account"] = categorise.doc_account(d, rec["direction"])
            party = (d.seller_gstin if rec["direction"] == "purchase" else d.buyer_gstin) or d.seller_name
            k = (rec["kind"], party.upper(), d.number.upper())
            if k in seen and not rec["key"].startswith("register:"):
                other = seen[k]
                iid = f"duplicate:{d.file}"
                self.ask("duplicate", d.file, f"{d.file} and {other['doc'].file} are both {d.number} from the same party. "
                         "Is one a copy?", [("discard", f"Discard {d.file}"), ("keep", "Keep both")], "discard",
                         impact=float(rec["total"]), confidence=0.9, refs=[d.file, other["doc"].file])
                if self.answer(iid) == "discard":
                    rec["status"] = "discarded"
                    continue
            seen.setdefault(k, rec)
        self.log("categorise")

    def step_reconcile(self):
        for t in self.bank:
            t.matched_docs, t.category, t.match_note = [], None, None
        for rec in self.active():
            rec.pop("paid_via", None)
        sales = self.active("sales")
        reconcile.match_b2c_receipts(self.bank, [r for r in sales if r["key"].startswith("register:")])
        reconcile.match_party_payments(self.bank, [r for r in sales if r["kind"] == "sales_invoice" and not r["key"].startswith("register:")], "in")
        # a bill dated outside the month waits for its own question before anything else is asked about it
        purchases = [r for r in self.active("purchase") if not self._open(f"wrong_period:{r['doc'].file}")]
        reconcile.match_party_payments(self.bank, [r for r in purchases if r["kind"] == "purchase_invoice"], "out")
        reconcile.match_2b(purchases, self.gstr2b)
        for rec in purchases:
            d = rec["doc"]
            gst_amt = rec["total"] - sum((l.taxable_value for l in d.lines), Decimal(0))
            if self.review.get(f"invalid_gstin:{d.file}"):
                continue  # already escalated; not claimable either way
            if rec["in_2b"] is False and gst_amt > 0:
                self.ask("not_in_2b", d.file, f"{d.number} from {d.seller_name} (GST Rs {gst_amt}) is not in your GSTR-2B. "
                         "The supplier may not have filed yet. Defer the credit to a later month?",
                         [("defer", "Defer the credit"), ("claim", "Claim it anyway")], "defer", impact=float(gst_amt), confidence=0.95)
            elif rec["in_2b"] is None:
                self.ask("2b_value_mismatch", d.file, f"{d.number}: {rec['2b_note']}.",
                         [("defer", "Defer the credit until it matches"), ("claim", "Claim as per invoice")], "defer",
                         impact=float(gst_amt), confidence=0.8)
        # Ask about bank lines only once every document is readable: a photo keyed in later may explain a payment.
        docs_pending = any(i.type in ("unreadable_document", "duplicate") and i.status == "open" for i in self.review.values())
        raised = set()
        bills = [r for r in purchases if r["kind"] == "purchase_invoice"]
        for t in self.bank:
            if t.matched_docs or t.withdrawal <= 0:
                continue
            cands = reconcile.unpaid_with_amount(t, bills)
            if len(cands) != 1:
                continue
            rec = cands[0]
            d = rec["doc"]
            iid = f"payment_name_mismatch:{t.ref}"
            raised.add(iid)
            if docs_pending:
                continue
            self.ask("payment_name_mismatch", t.ref, f"Rs {t.withdrawal} paid on {t.date} to '{t.narration}' is exactly the "
                     f"amount of {d.number} from {d.seller_name}, but the names do not match. Is this the payment for that bill?",
                     [("match", f"Yes, it pays {d.number}"), ("no", "No, it is something else")], "match",
                     impact=float(t.withdrawal), confidence=0.7, refs=[t.ref, d.file], payload={"doc": d.number})
            if self.answer(iid) == "match":
                t.matched_docs, t.category = [d.number], rec["account"]
                t.match_note = f"payment for {d.number} (payee name confirmed by reviewer)"
                rec["paid_via"] = [t.ref]
        for t in self.bank:
            if t.matched_docs:
                continue
            if f"payment_name_mismatch:{t.ref}" in raised and self.answer(f"payment_name_mismatch:{t.ref}") != "no":
                t.category, t.match_note = "Suspense", "waiting for the reviewer to confirm the payee"
                continue
            acct, conf, why = categorise.categorise_bank_line(t)
            t.category, t.match_note = acct, why
            # A model guess is not enough for a large payment with no invoice; only a clear rule (bank charges, ATM) is.
            if t.withdrawal > PAYMENT_ESCALATE_ABOVE and not why.startswith("rule:"):
                raised.add(f"payment_without_invoice:{t.ref}")
                if docs_pending:
                    t.category = "Suspense"
                    continue
                self.ask("payment_without_invoice", t.ref, f"Rs {t.withdrawal} paid on {t.date} ('{t.narration}') has no invoice. "
                         "What was it?", [("expense_no_itc", "Business purchase, no GST credit"), ("drawings", "Personal / owner drawings"),
                                          ("ask_invoice", "I will get the invoice")], "expense_no_itc", impact=float(t.withdrawal),
                         confidence=conf)
                ans = self.answer(f"payment_without_invoice:{t.ref}")
                if ans:
                    t.category = {"expense_no_itc": "Purchases - no invoice", "drawings": "Drawings"}.get(ans, "Suspense")
            elif acct == "Unidentified":
                t.category = "Sundry expenses" if t.withdrawal else "Unidentified receipts"
        for iid, item in self.review.items():  # a question whose cause has gone away is withdrawn, not left hanging
            if item.type in ("payment_without_invoice", "payment_name_mismatch") and iid not in raised:
                item.status = "withdrawn"
        self._check_unclaimed_2b()
        self.log("reconcile", f"{sum(1 for t in self.bank if t.matched_docs)} of {len(self.bank)} bank lines matched")

    # Answers that keep a bill in the books, used when the reviewer asks to claim credit they had dropped.
    KEEP_ANSWER = {"suspicious_instruction": "ack", "wrong_period": "keep", "tax_mismatch": "computed", "duplicate": "keep"}

    def _claims_credit(self, rec) -> bool:
        d = rec["doc"]
        ans = self.answer(f"not_in_2b:{d.file}") or self.answer(f"2b_value_mismatch:{d.file}")
        return (bool(rec["in_2b"]) or ans == "claim") and self.answer(f"invalid_gstin:{d.file}") != "no_itc"

    def _check_unclaimed_2b(self):
        """The reverse of the GSTR-2B match: credit the supplier has filed for us that this return does not claim.
        A wrong discard or a misread bill number would otherwise lose that credit with every check still passing."""
        if any(i.type in ("unreadable_document", "duplicate") and i.status == "open" for i in self.review.values()):
            return  # a photo still to be keyed in may be the missing bill
        by_key = {}
        for rec in self.records.values():
            d = rec.get("doc")
            if d is not None and rec.get("kind") == "purchase_invoice":
                by_key.setdefault(((d.seller_gstin or "").upper(), d.number.strip().upper()), []).append(rec)
        raised = set()
        for (ctin, num), hit in self.gstr2b.items():
            if hit.get("kind") != "invoice" or hit.get("itcavl", "Y") != "Y" or not hit.get("tax"):
                continue
            recs = by_key.get((ctin.upper(), num), [])
            active = [r for r in recs if r["status"] == "active"]
            if any(self._claims_credit(r) for r in active):
                continue
            if any(self._open(f"{t}:{r['doc'].file}") for r in recs for t in ("2b_value_mismatch", "not_in_2b", "invalid_gstin",
                                                                              "tax_mismatch", "wrong_period", "suspicious_instruction")):
                continue  # its own question comes first
            if any(self.answer(f"2b_value_mismatch:{r['doc'].file}") == "defer" or
                   self.answer(f"invalid_gstin:{r['doc'].file}") == "no_itc" for r in active):
                continue  # the reviewer already decided about this credit, with the amount in front of them
            name = hit.get("inum", num)
            amount = Decimal(str(hit["tax"]))
            cause = None
            for r in recs:
                for t in ("suspicious_instruction", "wrong_period", "tax_mismatch", "duplicate"):
                    if r["status"] == "discarded" and self.answer(f"{t}:{r['doc'].file}") == "discard":
                        cause = (f"{t}:{r['doc'].file}", r)
            ref = f"{ctin}/{name}"
            raised.add(f"unclaimed_2b_credit:{ref}")
            if cause:
                iid, r = cause
                self.ask("unclaimed_2b_credit", ref, f"Your GSTR-2B shows bill {name} from {ctin} with Rs {amount:,.2f} of GST "
                         f"credit, but this return does not claim it because {r['doc'].file} was discarded. The supplier has "
                         "filed this bill, so the credit is real unless the bill is not genuine.",
                         [("restore", f"Keep {r['doc'].file} and claim the credit"), ("leave", "Leave the credit unclaimed")],
                         "restore", impact=float(amount), confidence=0.9, refs=[r["doc"].file],
                         payload={"cause": iid, "record": r["key"]})
            else:
                close = [r["doc"].file for rs in by_key.values() for r in rs if r["status"] == "active"
                         and r["doc"].seller_gstin and r["doc"].seller_gstin.upper() == ctin.upper() and not self._claims_credit(r)]
                unread = [i.id.split(":", 1)[1] for i in self.review.values()
                          if i.type == "unreadable_document" and i.answer == "discard"]
                why = (f"No uploaded bill matches it. {', '.join(close)} from the same supplier is not matched to GSTR-2B: "
                       "check its bill number." if close else "No uploaded bill matches it.")
                if unread and not close:
                    why += f" It may be {' or '.join(unread[:3])}, discarded as unreadable."
                self.ask("unclaimed_2b_credit", ref, f"Your GSTR-2B shows bill {name} from {ctin} with Rs {amount:,.2f} of GST "
                         f"credit, but this return does not claim it. {why} The credit can still be claimed in a later "
                         "month once the bill is in the books.",
                         [("leave", "Leave it unclaimed this month")], "leave", impact=float(amount), confidence=0.9,
                         refs=close[:1] or [self.found.get("gstr2b") or "gstr2b.json"])
        for iid, item in self.review.items():
            if item.type == "unclaimed_2b_credit" and iid not in raised and item.status == "open":
                item.status = "withdrawn"

    def ledger(self) -> dict:
        """The approved month in the canonical format both calculators read."""
        docs = []
        for rec in sorted(self.active(), key=lambda r: (r["doc"].date, r["key"])):
            d = rec["doc"]
            party_gstin = d.buyer_gstin if rec["direction"] == "sales" else d.seller_gstin
            pos = d.place_of_supply or self.business["state_code"]
            state = party_gstin[:2] if party_gstin and party_gstin[:2] in gstin_mod.STATES else pos
            lines = []
            for i, ln in enumerate(d.lines):
                if self.answer(f"unknown_hsn:{d.file}#{i + 1}") or self.answer(f"rate_mismatch:{d.file}#{i + 1}") == "exclude" \
                        or self.answer(f"tax_mismatch:{d.file}#{i + 1}") == "exclude":
                    continue
                r = lookup(ln.hsn)
                if r is None:
                    continue
                # The sales register and many bills print no unit, so the reader falls back to "OTH"; the HSN
                # summary in GSTR-1 needs the real unit, which the rate table has for every code.
                uqc = ln.uqc if ln.uqc and ln.uqc != "OTH" else r.uqc
                line = {"description": ln.description, "hsn": ln.hsn, "qty": ln.qty, "uqc": uqc,
                        "rate": r.rate, "taxable_value": f"{ln.taxable_value:.2f}"}
                if rec["direction"] == "purchase" and r.blocked_itc:
                    line["itc_blocked"] = True
                lines.append(line)
            if not lines:
                continue
            entry = {"doc_id": rec["key"], "kind": rec["kind"], "number": d.number, "date": d.date,
                     "counterparty": {"name": d.buyer_name if rec["direction"] == "sales" else d.seller_name,
                                      "gstin": party_gstin, "state_code": state},
                     "place_of_supply": pos, "lines": lines,
                     "source": {"file": d.file.split("#")[0], "locator": d.file, "sha256": rec.get("source_sha256"),
                                "method": d.method}}
            if d.original_number:
                entry["original_number"] = d.original_number
            if rec["direction"] == "purchase":
                ans = self.answer(f"not_in_2b:{d.file}") or self.answer(f"2b_value_mismatch:{d.file}")
                entry["in_gstr2b"] = bool(rec["in_2b"]) or ans == "claim"
                if self.answer(f"invalid_gstin:{d.file}") == "no_itc":
                    entry["in_gstr2b"] = False
            docs.append(entry)
        return {"business": {"name": self.business["name"], "gstin": self.business["gstin"],
                             "state_code": self.business["state_code"]},
                "period": self.business["period"], "documents": docs}

    def step_tax(self):
        self.month = self.ledger()
        self.returns = tax.compute_returns(self.month)
        self.log("tax", f"cash payable Rs {self.returns['summary']['cash_payable_total']}")

    def step_qa(self):
        self.qa = critic.check(self)
        last = self.business.get("last_month_cash_payable")
        if last:
            now = self.returns["summary"]["cash_payable_total"]
            if abs(now - last) > 0.5 * last:
                self.ask("liability_swing", self.business["period"], f"Net GST payable moved from Rs {last} last month to "
                         f"Rs {now}. Approve before the return is finalised?", [("approve", "Approve"), ("hold", "Hold")],
                         "approve", impact=abs(now - last))
        self.log("qa", "passed" if self.qa["passed"] else f"{len(self.qa['failures'])} checks failed")

    def step_deliver(self):
        self.outputs = deliverable.write(self, self.workdir / "outputs")
        self.log("deliver", f"{len(self.outputs)} files")

    # ------------------------------------------------------------- driver
    def run(self, reviewer: Reviewer | None = None, max_rounds: int = 3) -> str:
        """Run until the case is done or waits for a person. Time and model calls are added up on every exit,
        including a pause for review, so a case's totals cover all of its runs."""
        t0 = time.time()
        router = get_router()
        self._calls_from = len(router.log)
        try:
            return self._run(reviewer, max_rounds)
        finally:
            self.llm_calls = getattr(self, "llm_calls", []) + [c.to_dict() for c in router.log[self._calls_from:]]
            self._calls_from = None
            self.timings["seconds"] = round(self.timings.get("seconds", 0) + time.time() - t0, 2)
            self.save()

    def calls_so_far(self) -> list[dict]:
        """Model calls of finished runs plus those of a run still in progress (for a live progress view)."""
        start = getattr(self, "_calls_from", None)
        live = [c.to_dict() for c in get_router().log[start:]] if start is not None else []
        return getattr(self, "llm_calls", []) + live

    def _run(self, reviewer: Reviewer | None, max_rounds: int) -> str:
        if self.status == "new":  # a case resumed after review skips intake and extraction
            self.status = "running"
            self.step_intake()
            self.step_extract()
        for _ in range(max_rounds):
            self.step_categorise()
            self.step_reconcile()
            pending = self.open_items(blocking_only=False)
            if not pending:
                break
            if reviewer is None:
                if self.open_items():
                    self.status = "awaiting_review"
                    return self.status
                break
            for ans in reviewer(self, pending):
                self.resolve(ans["id"], ans["answer"], ans.get("by", "reviewer"), ans.get("payload"))
        if self.open_items():
            self.status = "awaiting_review"
            return self.status
        self.step_tax()
        self.step_qa()
        if self.open_items() and reviewer:
            for ans in reviewer(self, self.open_items()):
                self.resolve(ans["id"], ans["answer"], ans.get("by", "reviewer"), ans.get("payload"))
        if self.open_items():
            self.status = "awaiting_review"
        elif not self.qa["passed"]:
            self.status = "qa_failed"
        else:
            self.step_deliver()
            self.status = "done"
        return self.status

    def resolve(self, iid: str, answer: str, by: str = "reviewer", payload: dict | None = None):
        item = self.review[iid]
        if answer not in {o.key for o in item.options}:
            raise ValueError(f"{answer!r} is not an option for {iid}")
        if item.type == "unreadable_document" and answer == "manual" and not (payload or item.payload):
            raise ValueError("manual entry needs the invoice fields in `payload`")
        item.status, item.answer, item.answered_by = "resolved", answer, by
        if payload is not None and item.type != "unclaimed_2b_credit":  # that item's payload is Munshi's, not the reviewer's
            item.payload = payload
        if item.type == "unclaimed_2b_credit" and answer == "restore":
            cause = self.review[item.payload["cause"]]
            cause.answer, cause.answered_by = self.KEEP_ANSWER[cause.type], by
            rec = self.records[item.payload["record"]]
            if rec["status"] == "discarded":
                rec["status"] = "active"

    # --------------------------------------------------------- persistence
    def save(self):
        state = {
            "case_id": self.case_id, "status": self.status, "history": self.history, "business": self.business,
            "review": [json.loads(i.model_dump_json()) for i in self.review.values()],
            "bank": [json.loads(t.model_dump_json()) for t in self.bank],
            "documents": [{**{k: v for k, v in r.items() if k != "doc"}, "total": str(r.get("total", "")),
                           "doc": json.loads(r["doc"].model_dump_json()) if r.get("doc") else None}
                          for r in self.records.values()],
            "qa": self.qa, "outputs": self.outputs, "timings": self.timings,
            "llm_calls": getattr(self, "llm_calls", []),
        }
        (self.workdir / "state.json").write_text(json.dumps(state, indent=2, default=str))
