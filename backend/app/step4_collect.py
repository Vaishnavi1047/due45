"""STEP 4 - COLLECT: make paying easy, and notice the money by itself.

IN : an invoice, later a "money received" call from the payment gateway
OUT: a UPI link + QR code, and an invoice marked as paid
"""
import hashlib
import hmac
import io
from urllib.parse import quote, urlencode

import qrcode
import qrcode.image.svg
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import config
from .database import DemoFuture, Invoice, Payment
from .step3_escalate import cancel_waiting


def discount_on(invoice, today) -> float:
    if invoice.discount_until and today <= invoice.discount_until:
        return round(invoice.amount * config.EARLY_PAY_DISCOUNT, 2)
    return 0.0


def balance(invoice, today) -> float:
    """What the buyer still has to pay today."""
    if invoice.paid_on:
        return 0.0
    received = sum(p.amount for p in invoice.payments)
    return max(0.0, round(invoice.amount - discount_on(invoice, today) - received, 2))


def upi_link(invoice, supplier, amount: float) -> str:
    """The standard UPI link. Any UPI app opens it with everything filled in."""
    return "upi://pay?" + urlencode({
        "pa": supplier.upi_id, "pn": supplier.name, "am": f"{amount:.2f}", "cu": "INR",
        "tr": invoice.number, "tn": f"Invoice {invoice.number}",
    }, quote_via=quote)


def qr_svg(text: str) -> bytes:
    out = io.BytesIO()
    qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, border=2).save(out)
    return out.getvalue()


# ------------------------------------------------------------- payment webhook
def sign(body: bytes) -> str:
    """HMAC: a stamp only someone who knows the secret can make."""
    return hmac.new(config.WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()


def signature_is_valid(body: bytes, signature: str) -> bool:
    # compare_digest takes the same time for every guess, so it leaks nothing
    return hmac.compare_digest(sign(body).encode(), signature.encode())


def record_payment(db, event_id: str, pay_token: str, amount: float, today) -> str:
    """Returns 'paid', 'part_paid' or 'duplicate'.

    WHY event_id: gateways send the same event again if our answer was slow.
    The database refuses a second row with the same event_id, so money is
    never counted twice. This property is called idempotency.
    """
    if amount <= 0:
        raise ValueError("Amount must be more than zero")
    # with_for_update locks the row in PostgreSQL, so two payments can't clash
    invoice = db.scalar(select(Invoice).where(Invoice.pay_token == pay_token).with_for_update())
    if invoice is None:
        raise LookupError("No invoice for this payment")
    due_before = balance(invoice, today)
    db.add(Payment(invoice=invoice, event_id=event_id, amount=amount, received_on=today))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return "duplicate"
    if amount >= due_before - 0.01:
        mark_paid(db, invoice, today)
    db.commit()
    return "paid" if invoice.paid_on else "part_paid"


def mark_paid(db, invoice, day):
    invoice.paid_on = invoice.paid_on or day
    cancel_waiting(invoice, "Invoice was paid")      # never chase someone who has paid
    future = db.get(DemoFuture, invoice.id)
    if future:
        db.delete(future)
