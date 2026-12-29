"""Follows the product from file to payment, through the real web addresses."""
import json
from datetime import date
from types import SimpleNamespace

from app.step1_ingest import gstin_is_valid
from app.step3_escalate import plan
from app.step4_collect import sign

SETTINGS = dict(name="Sangam", udyam_number="UDYAM-UP-00-0000000", size="small", is_trader=False,
                upi_id="sangam@examplebank", bank_details="Example Bank")
VALID = "09DEMFX0000X1Z5"


def upload(client, text):
    return client.post("/api/import", files={"file": ("a.csv", text.encode())})


def new_invoice(client, number, amount=1000):
    r = upload(client, f"invoice_no,date,buyer,gstin,amount,credit days\n{number},2026-12-20,Sharma Textiles,{VALID},{amount},30\n")
    assert r.json()["added"] == 1, r.text
    row = client.get(f"/api/invoices?status=open&search={number}").json()["rows"][0]
    return client.get(f"/api/invoices/{row['id']}").json()


def hook(client, body, signature=None):
    raw = json.dumps(body).encode()
    return client.post("/api/webhooks/payment", content=raw, headers={"X-Signature": signature or sign(raw)})


def test_gstin_check():
    assert gstin_is_valid(VALID)
    assert not gstin_is_valid(VALID[:-1] + "6")


def test_import_keeps_good_rows_and_explains_bad_ones(client):
    r = upload(client, "Voucher No.,Date,Particulars,GSTIN/UIN,Gross Total,Credit Days\n"
                       f"T-1,05-12-2026,New Shop,{VALID},\"1,18,000\",\n"
                       f"T-1,05-12-2026,New Shop,{VALID},500,\n"
                       f"T-2,05-12-2026,New Shop,{VALID},nan,\n"
                       "T-3,05-12-2026,New Shop,WRONG,500,\n").json()
    assert r["added"] == 1 and [e["line"] for e in r["errors"]] == [3, 4, 5]
    row = client.get("/api/invoices?status=late&search=T-1").json()["rows"][0]
    assert row["accepted_on"] == "2026-12-05"        # day first, not 12 May
    assert row["allowed_days"] == 15 and row["risk"] is not None


def test_import_rejects_a_file_without_needed_columns(client):
    assert upload(client, "a,b\n1,2\n").status_code == 400


def test_import_can_add_a_new_buyer_after_demo_seed(client):
    response = upload(
        client,
        "invoice_no,date,buyer,gstin,amount\n"
        "NEW-BUYER-1,2026-12-20,New Horizon Snacks,09DEMCX9001X1ZS,118000\n",
    )
    assert response.status_code == 200, response.text
    assert response.json()["added"] == 1
    invoices = client.get("/api/invoices?status=open&search=NEW-BUYER-1").json()["rows"]
    assert len(invoices) == 1 and invoices[0]["risk"] is not None


def test_riskier_bills_are_warned_earlier():
    bill = lambda risk: SimpleNamespace(risk=risk, accepted_on=date(2026, 1, 1), deadline=date(2026, 2, 15))
    when = lambda risk: {s["step"]: s["on"] for s in plan(bill(risk))}
    assert when(0.9)["tax_note"] < when(0.45)["tax_note"] < when(0.1)["tax_note"]
    for risk in (0.1, 0.45, 0.9, None):
        days = [s["on"] for s in plan(bill(risk))]
        assert days == sorted(days)


def test_daily_run_twice_sends_nothing_twice(client):
    client.post("/api/run-daily")
    assert client.post("/api/run-daily").json() == {"sent": 0, "waiting": 0, "failed": 0}


def test_legal_messages_wait_for_the_owner(client):
    for a in client.get("/api/actions?status=waiting").json():
        assert a["step"] in ("tax_note", "recourse")


def test_owner_can_approve_only_once(client):
    a = client.get("/api/actions?status=waiting").json()[0]
    assert client.post(f"/api/actions/{a['id']}/approve").json()["status"] == "sent"
    assert client.post(f"/api/actions/{a['id']}/approve").status_code == 409


def test_traders_get_no_legal_text(client):
    client.put("/api/settings", json=SETTINGS | {"is_trader": True})
    drafts = client.get("/api/actions?status=waiting").json()
    late = client.get("/api/invoices?status=late").json()["rows"][0]["id"]
    pdf = client.get(f"/api/invoices/{late}/recourse.pdf").status_code
    client.put("/api/settings", json=SETTINGS)
    assert drafts and not any("MSMED" in d["message"] or "ODR" in d["message"] for d in drafts)
    assert pdf == 409


def test_payment_needs_a_valid_signature(client):
    inv = new_invoice(client, "P-1")
    body = {"event_id": "e1", "pay_token": inv["pay_token"], "amount": 1000}
    assert hook(client, body, "forged").status_code == 401
    assert client.get(f"/api/invoices/{inv['id']}").json()["paid_on"] is None


def test_same_payment_event_counts_once_and_part_payments_add_up(client):
    inv = new_invoice(client, "P-2")
    body = {"event_id": "e2", "pay_token": inv["pay_token"], "amount": 400}
    assert hook(client, body).json()["result"] == "part_paid"
    assert hook(client, body).json()["result"] == "duplicate"
    assert client.get(f"/api/invoices/{inv['id']}").json()["balance"] == 600
    assert hook(client, body | {"event_id": "e3", "amount": 600}).json()["result"] == "paid"
    assert client.get(f"/api/pay/{inv['pay_token']}").json()["paid"] is True


def test_buyer_page_hides_the_risk_and_uses_bank_transfer_for_big_bills(client):
    inv = new_invoice(client, "P-3", 250000)
    page = client.get(f"/api/pay/{inv['pay_token']}").json()
    assert page["upi_ok"] is False and "risk" not in page
    assert client.get("/api/pay/guess").status_code == 404


def test_disputed_bills_are_not_chased(client):
    a = client.get("/api/actions?status=waiting").json()[0]
    client.post(f"/api/invoices/{a['invoice_id']}/dispute")
    assert client.post(f"/api/actions/{a['id']}/approve").status_code == 409


def test_replay_helps_more_when_more_buyers_respond(client):
    saved = [client.get(f"/api/replay?level={x}").json()["days_saved"] for x in ("cautious", "expected", "optimistic")]
    assert 0 < saved[0] < saved[1] < saved[2]


def test_recourse_pdf_and_time_travel_and_retrain(client):
    late = client.get("/api/invoices?status=late").json()["rows"][0]["id"]
    assert client.get(f"/api/invoices/{late}/recourse.pdf").content.startswith(b"%PDF")
    assert client.post("/api/demo/advance?days=7").json()["paid"] > 0
    assert client.get("/api/dashboard").json()["today"] == "2027-01-02"
    assert client.post("/api/model/retrain").json()["trained_on"] == "2027-01-02"
