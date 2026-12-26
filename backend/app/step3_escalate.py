"""STEP 3 - ESCALATE: decide which message goes out, when, and who approves it.

IN : unpaid invoices with their risk
OUT: Action rows. Friendly ones are sent. Legal ones wait for the owner.

WHY RULES AND NOT AI: the owner must be able to predict what the app will do.
The model only decides how EARLY we act; the rules decide WHAT we do.
"""
from datetime import timedelta

from sqlalchemy import select

from . import config, legal
from .database import Action, Invoice, Supplier, today
from .messages import write_message
from .notify import deliver
from .step2_predict import band

#            friendly nudge   tax note            after the deadline
#            (day number)     (days BEFORE it)    (days AFTER it)
TIMING = {
    "low":    {"nudge": 10,   "tax_note": 3,      "recourse": 7},
    "medium": {"nudge": 7,    "tax_note": 7,      "recourse": 3},
    "high":   {"nudge": 7,    "tax_note": 10,     "recourse": 1},
}
CHANNEL = {"pay_link": "whatsapp+email", "nudge": "whatsapp", "tax_note": "email", "recourse": "email"}
NEEDS_OWNER = {"tax_note", "recourse"}


def plan(invoice) -> list[dict]:
    """The full timetable of one invoice."""
    risk = band(invoice.risk)
    timing = TIMING["medium" if risk == "unknown" else risk]
    start, deadline = invoice.accepted_on, invoice.deadline
    nudge = start + timedelta(days=timing["nudge"])
    # at least 2 days after the nudge, but never after the deadline
    tax_note = min(max(deadline - timedelta(days=timing["tax_note"]), nudge + timedelta(days=2)), deadline)
    steps = [("pay_link", start), ("nudge", nudge), ("tax_note", tax_note),
             ("recourse", deadline + timedelta(days=timing["recourse"]))]
    if nudge >= tax_note:                       # very short credit period: skip the nudge
        steps.pop(1)
    return [{"step": s, "on": d, "channel": CHANNEL[s], "needs_owner": s in NEEDS_OWNER} for s, d in steps]


def run_daily(db) -> dict:
    """Run once a day. Safe to run twice: a step is never created again for the same invoice."""
    now, supplier = today(db), db.get(Supplier, 1)
    covered = legal.supplier_is_covered(supplier.size, supplier.is_trader)
    count = {"sent": 0, "waiting": 0, "failed": 0}
    open_invoices = db.scalars(select(Invoice).where(Invoice.paid_on.is_(None), Invoice.disputed.is_(False))).all()
    for invoice in open_invoices:
        due = [s for s in plan(invoice) if s["on"] <= now]
        if not due:
            continue
        current = due[-1]                       # only the newest step; never a flood of old ones
        if any(a.step == current["step"] for a in invoice.actions):
            continue
        for old in invoice.actions:             # an unanswered older draft is now out of date
            if old.status == "waiting":
                old.status, old.note = "cancelled", "Replaced by the next step"

        if current["step"] == "pay_link" and band(invoice.risk) == "medium":
            invoice.discount_until = invoice.accepted_on + timedelta(days=config.EARLY_PAY_DAYS)
        action = Action(invoice=invoice, step=current["step"], channel=current["channel"], created_on=now,
                        status="waiting", message=_message(current["step"], invoice, supplier, covered, now))
        db.add(action)
        if not current["needs_owner"]:
            action.status, action.note = deliver(action.channel, invoice.buyer, action.message)
            action.decided_on = now
        count[action.status] += 1
    db.commit()
    return count


def decide(db, action_id: int, approve: bool) -> Action:
    """The owner pressed Approve or Reject."""
    action, now = db.get(Action, action_id), today(db)
    if action is None:
        raise LookupError("No such message")
    if action.status not in ("waiting", "failed"):
        raise ValueError(f"This message is already {action.status}")
    invoice = action.invoice
    if approve and (invoice.paid_on or invoice.disputed):
        raise ValueError("This invoice is paid or disputed, so nothing was sent")
    if approve:
        # write it again, so that the interest and days are correct TODAY
        supplier = db.get(Supplier, 1)
        covered = legal.supplier_is_covered(supplier.size, supplier.is_trader)
        action.message = _message(action.step, invoice, supplier, covered, now)
        action.status, action.note = deliver(action.channel, invoice.buyer, action.message)
    else:
        action.status = "rejected"
    action.decided_on = now
    db.commit()
    return action


def cancel_waiting(invoice, why: str):
    for action in invoice.actions:
        if action.status == "waiting":
            action.status, action.note = "cancelled", why


def refresh_drafts(db):
    """Rewrite waiting drafts, for example after the supplier's legal cover changed."""
    supplier, now = db.get(Supplier, 1), today(db)
    covered = legal.supplier_is_covered(supplier.size, supplier.is_trader)
    for action in db.scalars(select(Action).where(Action.status == "waiting")):
        action.message = _message(action.step, action.invoice, supplier, covered, now)
    db.commit()


def _message(step, invoice, supplier, covered, now):
    return write_message(step, invoice, legal.buyer_cost(invoice, now), supplier, covered)
