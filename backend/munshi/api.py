"""HTTP API for the customer upload page, the case timeline and the reviewer console.

    uvicorn munshi.api:app --reload   (from backend/, or `make api`)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import traceback
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .gstin import validate
from .llm import get_router
from .paths import ROOT
from .pipeline import Case

DATA_DIR = Path(os.getenv("MUNSHI_DATA_DIR", ROOT / "var"))
app = FastAPI(title="Munshi", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("MUNSHI_CORS", "http://localhost:3000").split(","),
                   allow_methods=["*"], allow_headers=["*"])
CASES: dict[str, Case] = {}
# Model answers for visitors' uploads must not outlive their case, so the API never adds to recordings/
# (it still reads the committed ones, which is how the sample months replay without spending free quota).
get_router().recordings.save = False


def _case(case_id: str) -> Case:
    if case_id not in CASES:
        raise HTTPException(404, "no such case")
    return CASES[case_id]


def _verify(c: Case) -> dict:
    sys.path.insert(0, str(ROOT))
    from verifier.verify import verify

    res = verify(c.workdir / "outputs", c.inputs)
    return {"verified": all(r["passed"] for r in res), "checks": res}


def _run(c: Case) -> None:
    """Run the pipeline, then, if it closed the month, the independent verifier: "ready to file" needs both."""
    c.verification = None
    c.run(None)
    if c.status == "done":
        c.verification = _verify(c)


def _ready(c: Case) -> tuple[bool, list[str]]:
    """Ready to file only when the month is closed, nothing at all is left open (warnings included) and the
    independent verifier passed. Otherwise say what is in the way."""
    if c.status != "done" or getattr(c, "busy", False):
        return False, []
    why = [f"Open: {i.question}" for i in c.open_items(blocking_only=False)]
    v = getattr(c, "verification", None)
    if v is None:
        why.append("The independent verifier has not run on these returns")
    else:
        why += [f"Verifier: {r['check']} ({'; '.join(map(str, r['details'][:3]))})" for r in v["checks"] if not r["passed"]]
    return not why, why


def _start(c: Case, background: bool) -> None:
    """Run (or resume) a case. In the background, the call returns at once and GET /cases/{id} shows progress."""
    if getattr(c, "busy", False):
        raise HTTPException(409, "the case is already running")
    if not background:
        _run(c)
        return

    def work():
        try:
            _run(c)
        except Exception as e:  # noqa: BLE001 - reported to the client through the case view
            c.error = f"{type(e).__name__}: {e}"
            traceback.print_exc()
        finally:
            c.busy = False

    c.busy, c.error = True, None
    threading.Thread(target=work, daemon=True).start()


def _documents(c: Case) -> list[dict]:
    out = []
    for r in list(c.records.values()):
        d = r.get("doc")
        party = None if d is None else (d.buyer_name if r["direction"] == "sales" else d.seller_name)
        out.append({"key": r["key"], "status": r["status"], "kind": r.get("kind"),
                    "file": d.file if d else r.get("file"), "number": d.number if d else None,
                    "date": d.date if d else None, "party": party,
                    "taxable": f"{sum(l.taxable_value for l in d.lines):.2f}" if d else None,
                    "total": f"{r['total']:.2f}" if d and r.get("total") else None,
                    "method": d.method if d else None, "second_read": d.second_read if d else None,
                    "flags": list(r.get("flags", []))})
    return out


def _view(c: Case) -> dict:
    for _ in range(5):  # a background run may change the case while we read it; just read again
        try:
            return _view_once(c)
        except RuntimeError:
            continue
    return _view_once(c)


def _view_once(c: Case) -> dict:
    ready, not_ready = _ready(c)
    files = sorted(str(p.relative_to(c.inputs)) for p in c.inputs.rglob("*") if p.is_file()) if c.inputs.is_dir() else []
    return {
        "case_id": c.case_id, "status": "running" if getattr(c, "busy", False) else c.status,
        "error": getattr(c, "error", None), "business": c.business, "timeline": list(c.history),
        "files": files, "documents_detail": _documents(c),
        "review": [json.loads(i.model_dump_json()) for i in list(c.review.values()) if i.status != "withdrawn"],
        "summary": c.returns["summary"] if c.returns else None,
        "gstr3b": c.returns["gstr3b"] if c.returns else None,
        "qa": c.qa, "outputs": c.outputs, "ready_to_file": ready, "not_ready": not_ready, "llm_calls": c.calls_so_far(), "timings": c.timings,
        "documents": len([r for r in c.records.values() if r["status"] == "active"]),
        "bank_lines": len(c.bank), "bank_matched": sum(1 for t in c.bank if t.matched_docs),
    }


@app.get("/health")
def health():
    r = get_router()
    return {"ok": True, "llm_mode": r.mode, "providers": {k: p.available() for k, p in r.providers.items()}}


@app.get("/gstin/{gstin}")
def check_gstin(gstin: str):
    ok, why = validate(gstin)
    return {"gstin": gstin, "valid": ok, "reason": why}


@app.post("/cases")
async def create_case(name: str = Form(...), gstin: str = Form(...), period: str = Form(...),
                      business_type: str = Form(""), files: list[UploadFile] = File(...), background: bool = False):
    ok, why = validate(gstin)
    if not ok:
        raise HTTPException(422, f"GSTIN is not valid: {why}")
    case_id = uuid.uuid4().hex  # 128 random bits: the id in the case link is what keeps the case private
    inputs = DATA_DIR / case_id / "inputs"
    (inputs / "invoices").mkdir(parents=True)
    (inputs / "business.json").write_text(json.dumps({"name": name, "gstin": gstin.upper(), "state_code": gstin[:2],
                                                      "period": period, "business_type": business_type}))
    for f in files:
        fname = Path(f.filename or "upload").name
        dest = inputs / ("invoices" if Path(fname).suffix.lower() in (".pdf", ".jpg", ".jpeg", ".png") else ".") / fname
        dest.write_bytes(await f.read())
    c = Case(inputs, DATA_DIR / case_id / "work", case_id)
    CASES[case_id] = c
    _start(c, background)
    return _view(c)


@app.post("/cases/sample")
def sample_case(archetype: str = "kirana", seed: int = 42, background: bool = False, hard: bool = False):
    """Create a case from a freshly generated synthetic month (for demos and judges)."""
    sys.path.insert(0, str(ROOT))
    from datagen.generate import write_case

    case_id = f"sample-{archetype}-{seed}-{uuid.uuid4().hex[:4]}"
    root = write_case(DATA_DIR / "samples", case_id, seed, archetype, hard=hard)
    c = Case(root / "inputs", DATA_DIR / case_id / "work", case_id)
    CASES[case_id] = c
    _start(c, background)
    return _view(c)


# There is deliberately no endpoint that lists cases: a case is reachable only by its unguessable id,
# so one visitor cannot browse another's uploads. See docs/privacy.md.


@app.get("/cases/{case_id}")
def get_case(case_id: str):
    return _view(_case(case_id))


class Answer(BaseModel):
    answer: str
    payload: dict | None = None
    by: str = "reviewer"


@app.post("/cases/{case_id}/review/{item_id:path}")
def answer_item(case_id: str, item_id: str, body: Answer, background: bool = False):
    c = _case(case_id)
    if getattr(c, "busy", False):
        raise HTTPException(409, "the case is running; answer once it stops")
    if item_id not in c.review:
        raise HTTPException(404, "no such review item")
    try:
        c.resolve(item_id, body.answer, body.by, body.payload)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if not c.open_items():
        _start(c, background)  # resume once nothing blocking is waiting
    return _view(c)


@app.post("/cases/{case_id}/resume")
def resume(case_id: str, background: bool = False):
    c = _case(case_id)
    _start(c, background)
    return _view(c)


@app.get("/cases/{case_id}/inputs/{path:path}")
def input_file(case_id: str, path: str):
    """An uploaded file (invoice photo or PDF, bank statement...), so a reviewer can see what they are keying in."""
    c = _case(case_id)
    root = c.inputs.resolve()
    target = (c.inputs / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404, "no such file")
    return FileResponse(target)


@app.get("/cases/{case_id}/files/{name}")
def download(case_id: str, name: str):
    c = _case(case_id)
    path = (c.workdir / "outputs" / name).resolve()
    if path.parent != (c.workdir / "outputs").resolve() or not path.is_file():
        raise HTTPException(404, "no such file")
    return FileResponse(path)


@app.get("/cases/{case_id}/verify")
def verify_case(case_id: str):
    c = _case(case_id)
    if c.status != "done":
        raise HTTPException(409, "the case is not finished")
    c.verification = _verify(c)
    return c.verification


@app.delete("/cases/{case_id}")
def delete_case(case_id: str):
    """Erase a case now: its uploads, working files and returns, and the in-memory record."""
    c = CASES.pop(case_id, None)
    if c:
        shutil.rmtree(c.workdir.parent, ignore_errors=True)  # DATA_DIR/<id>: uploads (inputs/) and work/
        if c.inputs.parent.parent == DATA_DIR / "samples":  # a generated sample keeps its inputs apart
            shutil.rmtree(c.inputs.parent, ignore_errors=True)
    return {"deleted": bool(c)}
