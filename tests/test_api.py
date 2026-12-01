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
    v = client.get(f"/cases/{case['case_id']}/verify").json()
    assert v["verified"], [c for c in v["checks"] if not c["passed"]]
    assert client.get(f"/cases/{case['case_id']}/files/gstr3b.json").status_code == 200
    assert client.get(f"/cases/{case['case_id']}/files/..%2Fstate.json").status_code == 404
