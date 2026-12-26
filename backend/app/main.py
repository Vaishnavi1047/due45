"""The front door: every web address the dashboard and the buyer page can call.

This file has no business logic. It checks the request, calls one of the five
steps, and returns JSON. Open http://localhost:8000/docs to try each one.
"""
import base64
import hmac
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import config, demo, legal, step1_ingest, step2_predict, step3_escalate, step4_collect, step5_measure
from .database import Action, Base, Buyer, Invoice, Session, Supplier, engine, today
from .recourse import recourse_pdf

PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
if not config.DEMO_MODE and not PASSWORD:
    raise RuntimeError("Set DASHBOARD_PASSWORD before running with DEMO_MODE=0")


@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    with Session() as db:
        if config.DEMO_MODE and db.get(Supplier, 1) is None:
            print("First start: creating demo data and training the model. About 20 seconds...")
            demo.reset(db)
            print("Ready. Open http://localhost:8000")
    yield


app = FastAPI(title="Dues45", lifespan=lifespan)


@app.middleware("http")
async def password_check(request: Request, call_next):
    """If DASHBOARD_PASSWORD is set, all owner pages need it. Buyers and the gateway don't."""
    path = request.url.path
    public = not path.startswith("/api") or path.startswith(("/api/pay/", "/api/webhooks/"))
    if PASSWORD and not public:
        expected = "Basic " + base64.b64encode(f"owner:{PASSWORD}".encode()).decode()
        if not hmac.compare_digest(request.headers.get("authorization", "").encode(), expected.encode()):
            return Response("Password needed", 401, {"WWW-Authenticate": "Basic"})
    return await call_next(request)


def get_db():
    with Session() as db:
        yield db


def find(db, invoice_id) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    return invoice


def by_token(db, token) -> Invoice:
    invoice = db.scalar(select(Invoice).where(Invoice.pay_token == token))
    if invoice is None:
        raise HTTPException(404, "This payment link is not valid")
    return invoice


def demo_only():
    if not config.DEMO_MODE:
        raise HTTPException(403, "Only available in demo mode")


# ------------------------------------------------------------ dashboard (step 5)
@app.get("/api/dashboard")
def dashboard(db=Depends(get_db)):
    now = today(db)
    df = step5_measure.load(db)
    unpaid = db.scalars(select(Invoice).where(Invoice.paid_on.is_(None))).all()
    in_time = [i for i in unpaid if i.deadline >= now]
    buyers = {}
    for i in in_time:                                  # average risk of each buyer, by money
        b = buyers.setdefault(i.buyer_id, {"name": i.buyer.name, "money": 0, "weighted": 0, "bills": 0})
        b["money"] += i.amount
        b["weighted"] += i.amount * (i.risk or 0)
        b["bills"] += 1
    watch = sorted(({"name": b["name"], "risk": b["weighted"] / b["money"], "money": b["money"], "bills": b["bills"]}
                    for b in buyers.values()), key=lambda b: -b["risk"] * b["money"])[:6]
    return {
        "today": now, "demo": config.DEMO_MODE, "supplier": db.get(Supplier, 1).name if db.get(Supplier, 1) else "",
        "dso": step5_measure.dso(df, now),
        "outstanding": sum(step4_collect.balance(i, now) for i in unpaid),
        "overdue": sum(step4_collect.balance(i, now) for i in unpaid if i.deadline < now),
        "paid_in_window": step5_measure.paid_in_window(df, now - step5_measure.timedelta(days=90), now),
        "at_risk": sum(step2_predict.band(i.risk) == "high" for i in in_time),
        "in_time": len(in_time),
        "waiting": db.scalar(select(func.count()).select_from(Action).where(Action.status == "waiting")),
        "watch": watch,
    }


@app.get("/api/replay")
def replay(level: Literal["cautious", "expected", "optimistic"] = "expected", db=Depends(get_db)):
    return step5_measure.replay(db, today(db), level)


# --------------------------------------------------------------------- invoices
def row(i: Invoice, now) -> dict:
    return {
        "id": i.id, "number": i.number, "buyer": i.buyer.name, "amount": i.amount, "accepted_on": i.accepted_on,
        "deadline": i.deadline, "allowed_days": (i.deadline - i.accepted_on).days, "age": (now - i.accepted_on).days,
        "paid_on": i.paid_on, "disputed": i.disputed, "risk": i.risk, "band": step2_predict.band(i.risk),
        "status": "paid" if i.paid_on else "disputed" if i.disputed else "late" if i.deadline < now else "open",
    }


@app.get("/api/invoices")
def invoices(status: Literal["open", "late", "disputed", "paid"] = "open", search: str = "",
             limit: int = Query(50, ge=1, le=500), db=Depends(get_db)):
    now = today(db)
    q = select(Invoice).join(Buyer)
    q = q.where(Invoice.paid_on.is_not(None) if status == "paid" else Invoice.paid_on.is_(None))
    if status in ("open", "late"):
        q = q.where(Invoice.disputed.is_(False),
                    Invoice.deadline < now if status == "late" else Invoice.deadline >= now)
    if status == "disputed":
        q = q.where(Invoice.disputed.is_(True))
    if search:
        like = f"%{search.lower()}%"
        q = q.where(func.lower(Buyer.name).like(like) | func.lower(Invoice.number).like(like))
    order = {"open": Invoice.risk.desc().nulls_last(), "late": Invoice.amount.desc(),
             "disputed": Invoice.amount.desc(), "paid": Invoice.paid_on.desc()}[status]
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    return {"total": total, "rows": [row(i, now) for i in db.scalars(q.order_by(order).limit(limit))]}


@app.get("/api/invoices/{invoice_id}")
def invoice_detail(invoice_id: int, db=Depends(get_db)):
    i, now, s = find(db, invoice_id), today(db), db.get(Supplier, 1)
    return row(i, now) | {
        "gstin": i.buyer.gstin, "industry": i.buyer.industry, "written_agreement": i.written_agreement,
        "reasons": i.reasons, "covered": legal.supplier_is_covered(s.size, s.is_trader),
        "cost": legal.buyer_cost(i, now), "balance": step4_collect.balance(i, now), "pay_token": i.pay_token,
        "plan": step3_escalate.plan(i),
        "actions": [{"id": a.id, "step": a.step, "status": a.status, "on": a.decided_on or a.created_on,
                     "message": a.message, "note": a.note} for a in sorted(i.actions, key=lambda a: a.id)],
    }


@app.post("/api/invoices/{invoice_id}/dispute")
def toggle_dispute(invoice_id: int, db=Depends(get_db)):
    i = find(db, invoice_id)
    i.disputed = not i.disputed
    if i.disputed:
        step3_escalate.cancel_waiting(i, "Invoice is disputed")
    db.commit()
    return {"disputed": i.disputed}


@app.get("/api/invoices/{invoice_id}/recourse.pdf")
def recourse(invoice_id: int, db=Depends(get_db)):
    i, now, s = find(db, invoice_id), today(db), db.get(Supplier, 1)
    if not legal.supplier_is_covered(s.size, s.is_trader):
        raise HTTPException(409, "The MSME payment law does not cover this supplier")
    if i.paid_on or i.deadline >= now:
        raise HTTPException(409, "This invoice is not overdue")
    return Response(recourse_pdf(i, s, now), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="claim-{i.id}.pdf"'})


# ---------------------------------------------------------------- import (step 1)
@app.post("/api/import")
def import_file(file: UploadFile = File(...), db=Depends(get_db)):
    content = file.file.read(5_000_001)
    if len(content) > 5_000_000:
        raise HTTPException(413, "The file is larger than 5 MB")
    try:
        result = step1_ingest.import_csv(db, content, today(db))
    except ValueError as problem:
        raise HTTPException(400, str(problem))
    result["scored"] = step2_predict.score_invoices(db)
    return result


# ------------------------------------------------------------- follow-ups (step 3)
@app.get("/api/actions")
def actions(status: Literal["waiting", "sent", "failed", "rejected", "cancelled"] = "waiting", db=Depends(get_db)):
    q = select(Action).join(Invoice).where(Action.status == status)
    q = q.order_by(Invoice.amount.desc() if status == "waiting" else Action.id.desc()).limit(200)
    return [{"id": a.id, "invoice_id": a.invoice_id, "number": a.invoice.number, "buyer": a.invoice.buyer.name,
             "amount": a.invoice.amount, "step": a.step, "channel": a.channel, "message": a.message,
             "status": a.status, "note": a.note, "on": a.decided_on or a.created_on} for a in db.scalars(q)]


@app.post("/api/actions/{action_id}/{decision}")
def decide(action_id: int, decision: Literal["approve", "reject"], db=Depends(get_db)):
    try:
        action = step3_escalate.decide(db, action_id, decision == "approve")
    except LookupError as problem:
        raise HTTPException(404, str(problem))
    except ValueError as problem:
        raise HTTPException(409, str(problem))
    return {"status": action.status, "note": action.note}


@app.post("/api/run-daily")
def run_daily(db=Depends(get_db)):
    """In production a scheduler (cron) calls this once every morning."""
    return step3_escalate.run_daily(db)


# ------------------------------------------------------- buyer payment page (step 4)
@app.get("/api/pay/{token}")
def pay_page(token: str, db=Depends(get_db)):
    """Public. Shows only what this buyer needs; never the risk score."""
    i, now, s = by_token(db, token), today(db), db.get(Supplier, 1)
    due = step4_collect.balance(i, now)
    return {
        "supplier": s.name, "buyer": i.buyer.name, "language": i.buyer.language, "number": i.number,
        "amount": i.amount, "discount": 0 if i.paid_on else step4_collect.discount_on(i, now), "due": due, "deadline": i.deadline,
        "paid": bool(i.paid_on), "demo": config.DEMO_MODE, "upi_ok": due <= config.UPI_LIMIT,
        "upi_link": step4_collect.upi_link(i, s, due), "bank_details": s.bank_details,
    }


@app.get("/api/pay/{token}/qr.svg")
def pay_qr(token: str, db=Depends(get_db)):
    i, s = by_token(db, token), db.get(Supplier, 1)
    link = step4_collect.upi_link(i, s, step4_collect.balance(i, today(db)))
    return Response(step4_collect.qr_svg(link), media_type="image/svg+xml")


@app.post("/api/pay/{token}/simulate", dependencies=[Depends(demo_only)])
async def simulate_payment(token: str, db=Depends(get_db)):
    """DEMO: plays the part of the payment gateway, signature included."""
    body = json.dumps({"event_id": "demo_" + secrets.token_hex(8), "pay_token": token,
                       "amount": step4_collect.balance(by_token(db, token), today(db))}).encode()
    return handle_webhook(body, step4_collect.sign(body), db)


@app.post("/api/webhooks/payment")
async def payment_webhook(request: Request, x_signature: str = Header(""), db=Depends(get_db)):
    """The payment gateway calls this when money arrives."""
    return handle_webhook(await request.body(), x_signature, db)


class PaymentEvent(BaseModel):
    event_id: str = Field(min_length=1, max_length=200)
    pay_token: str
    amount: float = Field(gt=0, allow_inf_nan=False)


def handle_webhook(body: bytes, signature: str, db):
    if not step4_collect.signature_is_valid(body, signature):      # check BEFORE reading the content
        raise HTTPException(401, "Wrong signature")
    try:
        event = PaymentEvent.model_validate_json(body)
        result = step4_collect.record_payment(db, event.event_id, event.pay_token, event.amount, today(db))
    except LookupError as problem:
        raise HTTPException(404, str(problem))
    except ValueError as problem:
        raise HTTPException(400, str(problem))
    return {"result": result}


# ------------------------------------------------------------------ model (step 2)
@app.get("/api/model")
def model_report():
    return step2_predict.read_report()


@app.post("/api/model/retrain")
def retrain(db=Depends(get_db)):
    """The closed loop: new payment results become new training examples."""
    try:
        report = step2_predict.train(db, today(db))
    except ValueError as problem:
        raise HTTPException(409, str(problem))
    step2_predict.score_invoices(db)
    return report


# --------------------------------------------------------------- settings and demo
class SupplierIn(BaseModel):
    name: str = Field(min_length=1)
    udyam_number: str = Field(pattern=r"^UDYAM-[A-Z]{2}-\d{2}-\d{7}$")
    size: Literal["micro", "small", "medium"]
    is_trader: bool
    upi_id: str = Field(pattern=r"^[\w.\-]+@[A-Za-z][\w]*$")
    bank_details: str


@app.get("/api/settings")
def get_settings(db=Depends(get_db)):
    s = db.get(Supplier, 1)
    if s is None:
        return None
    return {k: getattr(s, k) for k in SupplierIn.model_fields} | {
        "covered": legal.supplier_is_covered(s.size, s.is_trader), "bank_rate": legal.bank_rate_on(today(db))}


@app.put("/api/settings")
def save_settings(new: SupplierIn, db=Depends(get_db)):
    s = db.get(Supplier, 1)
    if s is None:
        s = Supplier(id=1)
        db.add(s)
    for key, value in new.model_dump().items():
        setattr(s, key, value)
    db.commit()
    step3_escalate.refresh_drafts(db)
    return get_settings(db)


@app.post("/api/demo/advance", dependencies=[Depends(demo_only)])
def advance(days: int = Query(7, ge=1, le=60), db=Depends(get_db)):
    return demo.advance(db, days)


@app.post("/api/demo/reset", dependencies=[Depends(demo_only)])
def reset(db=Depends(get_db)):
    demo.reset(db)
    return {"ok": True}


# The built React app. Must be last, so that /api/... is matched first.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="dashboard")
