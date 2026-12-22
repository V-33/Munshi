"""Record a sample month through the real API so the web app can replay it with no server and no model calls.

    make replay     (from the repo root; or: PYTHONPATH=backend:. .venv/bin/python frontend/scripts/record_replay.py)

It creates a sample case, answers each round of review items the way the eval oracle does (from the generator's
answer key), and saves every API response the web app needs under frontend/public/replay/<name>/:

    stages.json     the case view after each run, plus the answers given between runs
    inputs/...      the uploaded documents (so the reviewer console can show the photos)
    files/...       the deliverables (GSTR-1/3B JSON, ledger, P&L, owner note, ...)
    verify.json     the independent verifier's result

Nothing here is computed by the web app: every number it shows in replay comes from a real pipeline run.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
os.environ.setdefault("MUNSHI_LLM_MODE", "replay")

from fastapi.testclient import TestClient  # noqa: E402

from evals.oracle import Oracle  # noqa: E402
from munshi import api  # noqa: E402


def _public(view: dict) -> dict:
    return {k: v for k, v in view.items() if k not in ("key", "you", "reviewers")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archetype", default="kirana")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--name", default="sample-month")
    args = ap.parse_args()

    out = ROOT / "frontend" / "public" / "replay" / args.name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    client = TestClient(api.app)

    view = client.post(f"/cases/sample?archetype={args.archetype}&seed={args.seed}").json()
    case_id = view["case_id"]
    # answers go in with a reviewer key, as in the live app; keys and who-is-looking never reach the recording
    client.headers["X-Munshi-Key"] = view["key"]
    client.headers["X-Munshi-Key"] = client.post(f"/cases/{case_id}/reviewers", json={"name": "reviewer"}).json()["key"]
    view = _public(view)
    case = api.CASES[case_id]
    oracle = Oracle(case.inputs.parent / "answer_key")
    stages = []
    for _ in range(6):
        open_items = [i for i in case.review.values() if i.status == "open"]
        if view["status"] != "awaiting_review" or not open_items:
            stages.append({"view": view, "answers": []})
            break
        answers = oracle(case, open_items)
        for a in answers:
            a["by"] = "reviewer"
        stages.append({"view": view, "answers": answers})
        for a in answers:
            r = client.post(f"/cases/{case_id}/review/{a['id']}", json={"answer": a["answer"], "payload": a["payload"]})
            r.raise_for_status()
            view = _public(r.json())
    if view["status"] != "done":
        sys.exit(f"the case ended as {view['status']}, not done")

    shutil.copytree(case.inputs, out / "inputs", ignore=shutil.ignore_patterns("business.json"))
    shutil.copytree(case.workdir / "outputs", out / "files")
    (out / "verify.json").write_text(json.dumps(client.get(f"/cases/{case_id}/verify").json(), indent=1))
    (out / "stages.json").write_text(json.dumps({"case_id": args.name, "stages": stages}, indent=1, default=str))
    print(f"recorded {len(stages)} stages for {case_id} -> {out.relative_to(ROOT)}")
    write_reference()


def write_reference():
    """The rate table and state codes, so the entry form can check an HSN or a state as the reviewer types."""
    import csv

    ref = ROOT / "frontend" / "public" / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data" / "hsn_rates.csv") as f:
        hsn = {r["hsn"]: {"description": r["description"], "rate": r["rate"], "uqc": r["uqc"]} for r in csv.DictReader(f)}
    with open(ROOT / "data" / "state_codes.csv") as f:
        states = {r["code"]: r["name"] for r in csv.DictReader(f)}
    (ref / "hsn_rates.json").write_text(json.dumps(hsn, indent=1))
    (ref / "states.json").write_text(json.dumps(states, indent=1))


if __name__ == "__main__":
    main()
