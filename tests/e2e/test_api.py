from fastapi.testclient import TestClient


def test_sample_case_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("MUNSHI_DATA_DIR", str(tmp_path))
    import importlib

    import munshi.api as api

    importlib.reload(api)
    client = TestClient(api.app)
    assert client.get("/health").json()["ok"]
    assert client.get("/gstin/27AAPFU0939F1ZV").json()["valid"]
    case = client.post("/cases/sample", params={"archetype": "it_services", "seed": 5}).json()
    client.headers["X-Munshi-Key"] = case["key"]
    assert case["status"] in ("awaiting_review", "done")
    for _ in range(5):
        open_items = [i for i in case["review"] if i["status"] == "open"]
        if not open_items:
            break
        for item in open_items:
            ans = "discard" if item["type"] == "unreadable_document" else item["suggested"]
            r = client.post(f"/cases/{case['case_id']}/review/{item['id']}", json={"answer": ans})
            assert r.status_code == 200, r.text
            case = r.json()
    assert case["status"] == "done", case["qa"]
    assert case["ready_to_file"] and case["not_ready"] == []
    v = client.get(f"/cases/{case['case_id']}/verify").json()
    assert v["verified"], [c for c in v["checks"] if not c["passed"]]
    assert client.get(f"/cases/{case['case_id']}/files/gstr3b.json").status_code == 200
    assert client.get(f"/cases/{case['case_id']}/files/..%2Fstate.json").status_code == 404
    # the owner note's month-in-numbers line uses the P&L's own figures
    note = client.get(f"/cases/{case['case_id']}/files/owner_note.md").text
    pnl = dict(line.rsplit(",", 1) for line in client.get(f"/cases/{case['case_id']}/files/pnl.csv").text.splitlines()[1:])
    profit = float(pnl["Profit before stock adjustment and depreciation"])
    sales = float(pnl["Sales (net of returns)"])
    assert f"profit Rs {profit:,.2f}" in note and f"Sales Rs {sales:,.2f}" in note


def test_background_run_inputs_and_documents(tmp_path, monkeypatch):
    import importlib
    import time

    monkeypatch.setenv("MUNSHI_DATA_DIR", str(tmp_path))
    import munshi.api as api

    importlib.reload(api)
    client = TestClient(api.app)
    case = client.post("/cases/sample", params={"archetype": "kirana", "seed": 7, "background": True}).json()
    client.headers["X-Munshi-Key"] = case["key"]
    cid = case["case_id"]
    for _ in range(200):
        case = client.get(f"/cases/{cid}").json()
        if case["status"] != "running":
            break
        time.sleep(0.05)
    assert case["status"] in ("awaiting_review", "done") and case["error"] is None
    assert "bank_statement.csv" in case["files"] and any(f.startswith("invoices/") for f in case["files"])
    assert case["documents_detail"] and {"key", "status", "number", "party", "method"} <= set(case["documents_detail"][0])
    invoice = next(f for f in case["files"] if f.startswith("invoices/"))
    assert client.get(f"/cases/{cid}/inputs/{invoice}").status_code == 200
    assert client.get(f"/cases/{cid}/inputs/..%2F..%2Fwork%2Fstate.json").status_code == 404
    assert client.get(f"/cases/{cid}/inputs/invoices/../../../work/state.json").status_code == 404


def test_paused_case_keeps_its_time_and_model_calls(tmp_path, monkeypatch):
    """A run that stops for review still adds its seconds (the web app shows them), not only the final run."""
    import importlib

    monkeypatch.setenv("MUNSHI_DATA_DIR", str(tmp_path))
    import munshi.api as api

    importlib.reload(api)
    client = TestClient(api.app)
    case = client.post("/cases/sample", params={"archetype": "electronics", "seed": 101}).json()
    assert case["status"] == "awaiting_review"
    assert case["timings"]["seconds"] > 0
    assert isinstance(case["llm_calls"], list)


def test_cases_cannot_be_listed_and_delete_erases_files(tmp_path, monkeypatch):
    """Privacy: no endpoint lists other visitors' cases, and DELETE erases a case's files from disk."""
    import importlib

    monkeypatch.setenv("MUNSHI_DATA_DIR", str(tmp_path))
    import munshi.api as api

    importlib.reload(api)
    client = TestClient(api.app)
    case = client.post("/cases/sample", params={"archetype": "kirana", "seed": 9}).json()
    cid = case["case_id"]
    client.headers["X-Munshi-Key"] = case["key"]
    assert client.get("/cases").status_code in (404, 405)
    assert (tmp_path / cid).is_dir() and (tmp_path / "samples" / cid).is_dir()
    assert client.delete(f"/cases/{cid}").json() == {"deleted": True}
    assert not (tmp_path / cid).exists() and not (tmp_path / "samples" / cid).exists()
    assert client.get(f"/cases/{cid}").status_code == 404
    assert client.get(f"/cases/{cid}/inputs/bank_statement.csv").status_code == 404
    assert client.delete(f"/cases/{cid}").status_code == 404


def test_case_needs_its_key_and_roles_are_enforced(tmp_path, monkeypatch):
    """A case link without its key opens nothing. A reviewer key can read and answer but not delete or invite, and a
    decision is recorded under the name on the key that made it, not a name the client sends."""
    import importlib

    monkeypatch.setenv("MUNSHI_DATA_DIR", str(tmp_path))
    import munshi.api as api

    importlib.reload(api)
    client = TestClient(api.app)
    case = client.post("/cases/sample", params={"archetype": "it_services", "seed": 5}).json()
    cid, owner = case["case_id"], {"X-Munshi-Key": case["key"]}
    assert len(cid) > 40 and case["you"] == {"role": "owner", "name": "owner"}
    for headers in ({}, {"X-Munshi-Key": "guess"}):
        assert client.get(f"/cases/{cid}", headers=headers).status_code == 404
        assert client.get(f"/cases/{cid}/inputs/bank_statement.csv", headers=headers).status_code == 404
        assert client.delete(f"/cases/{cid}", headers=headers).status_code == 404
    assert client.get(f"/cases/{cid}/inputs/bank_statement.csv", params={"key": case["key"]}).status_code == 200
    inv = client.post(f"/cases/{cid}/reviewers", json={"name": "Priya (CA)"}, headers=owner).json()
    reviewer = {"X-Munshi-Key": inv["key"]}
    assert client.get(f"/cases/{cid}", headers=owner).json()["reviewers"] == ["Priya (CA)"]
    view = client.get(f"/cases/{cid}", headers=reviewer).json()
    assert view["you"]["role"] == "reviewer" and "reviewers" not in view and "key" not in view
    assert client.post(f"/cases/{cid}/reviewers", json={"name": "X"}, headers=reviewer).status_code == 403
    assert client.delete(f"/cases/{cid}", headers=reviewer).status_code == 403
    item = next(i for i in view["review"] if i["status"] == "open" and i["type"] != "unreadable_document")
    r = client.post(f"/cases/{cid}/review/{item['id']}", json={"answer": item["suggested"], "by": "the owner"}, headers=reviewer)
    assert next(i for i in r.json()["review"] if i["id"] == item["id"])["answered_by"] == "Priya (CA)"
    assert client.delete(f"/cases/{cid}/reviewers/Priya (CA)", headers=owner).json() == {"removed": True}
    assert client.get(f"/cases/{cid}", headers=reviewer).status_code == 404
    assert client.delete(f"/cases/{cid}", headers=owner).json() == {"deleted": True}


def test_api_never_writes_recordings():
    import munshi.api as api

    assert api.get_router().recordings.save is False
