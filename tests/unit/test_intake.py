import json

from munshi.agents import intake


def _write(p, rel, data):
    f = p / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data if isinstance(data, bytes) else data.encode())


def test_classify_and_duplicates(tmp_path):
    _write(tmp_path, "business.json", json.dumps({"gstin": "29AAAPZ1001A1ZB", "period": "2026-11"}))
    _write(tmp_path, "gstr2b.json", json.dumps({"data": {"rtnprd": "112026", "docdata": {}}}))
    _write(tmp_path, "bank.csv", "Txn Date,Narration,Ref No,Withdrawal,Deposit,Balance\n")
    _write(tmp_path, "pos.csv", "Bill No,Date,HSN,Qty\n")
    _write(tmp_path, "invoices/a.pdf", b"same")
    _write(tmp_path, "invoices/a copy.pdf", b"same")
    _write(tmp_path, "notes.txt", "hello")
    f = intake.classify(tmp_path)
    assert (f["business"], f["gstr2b"], f["bank"], f["register"]) == ("business.json", "gstr2b.json", "bank.csv", "pos.csv")
    assert f["invoices"] == ["invoices/a.pdf", "invoices/a copy.pdf"]  # the copy sorts last, so the original is read
    assert f["unknown"] == ["notes.txt"]
    assert intake.exact_duplicates(tmp_path, f["invoices"]) == {"invoices/a copy.pdf": "invoices/a.pdf"}


def test_load_bank(tmp_path):
    _write(tmp_path, "b.csv", "Txn Date,Narration,Ref No,Withdrawal,Deposit,Balance\n"
                              "05-11-2026,NEFT DR ANNAPURNA,N1,1050.00,,9000.00\n06-11-2026,UPI SETTLEMENT,U2,,20.50,9020.50\n")
    rows = intake.load_bank(tmp_path / "b.csv")
    assert [(r.ref, r.date, str(r.withdrawal), str(r.deposit)) for r in rows] == \
        [("N1", "2026-11-05", "1050.00", "0"), ("U2", "2026-11-06", "0", "20.50")]


def test_load_register_groups_rows_into_bills(tmp_path):
    hdr = "Bill No,Date,Customer State,Item,HSN,Qty,Unit Price,Taxable,GST %,CGST,SGST,IGST,Bill Total,Payment Mode\n"
    _write(tmp_path, "r.csv", hdr + "B-1,03/11/2026,29,Tea,0902,1,100.00,100.00,5,2.50,2.50,0.00,205.00,UPI\n"
                                   "B-1,03/11/2026,29,Sugar,1701,2,50.00,100.00,5,2.50,2.50,0.00,205.00,UPI\n")
    docs = intake.load_register(tmp_path / "r.csv", {"name": "S", "gstin": "29AAAPZ1001A1ZB", "state_code": "29"})
    assert len(docs) == 1 and len(docs[0].lines) == 2 and docs[0].payment_mode == "UPI"
    assert docs[0].file == "r.csv#rows=2,3"


def test_load_gstr2b(tmp_path):
    _write(tmp_path, "2b.json", json.dumps({"data": {"docdata": {
        "b2b": [{"ctin": "29AAACZ2002B1ZX", "inv": [{"inum": "pi-77", "val": 840.0}]}],
        "cdnr": [{"ctin": "07AAACZ6006F1ZJ", "nt": [{"ntnum": "CN-3", "val": 590.0}]}]}}}))
    m = intake.load_gstr2b(tmp_path / "2b.json")
    assert m[("29AAACZ2002B1ZX", "PI-77")]["kind"] == "invoice" and m[("07AAACZ6006F1ZJ", "CN-3")]["kind"] == "credit_note"


def test_register_row_against_a_bill_is_a_credit_note(tmp_path):
    from munshi.agents import intake
    p = tmp_path / "sales_register.csv"
    head = "Bill No,Date,Customer State,Item,HSN,Qty,Unit Price,Taxable,GST %,CGST,SGST,IGST,Bill Total,Payment Mode,Against Bill\n"
    p.write_text(head + "S-1,02/11/2026,29,Biscuits,1905,2,50.00,100.00,5,2.50,2.50,0.00,105.00,CASH,\n"
                        "R-1,03/11/2026,29,Biscuits,1905,1,50.00,50.00,5,1.25,1.25,0.00,52.50,REFUND,S-1\n")
    docs = {d.number: d for d in intake.load_register(p, {"name": "Shop", "gstin": "29AAAPZ1001A1ZB", "state_code": "29"})}
    assert docs["S-1"].title == "invoice" and docs["R-1"].title == "credit_note"
    assert docs["R-1"].original_number == "S-1" and docs["R-1"].payment_mode == "REFUND"
