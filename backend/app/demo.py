"""DEMO DATA: a made-up supplier, 40 made-up buyers and 2.5 years of invoices.

HOW IT WORKS: each buyer has a hidden "habit" (usual delay) and a hidden "cash
stress" that rises and falls over time. Stress makes them pay late AND file GST
late. The model never sees habit or stress; it must work them out from the
visible clues, just as it would with real buyers.

HONEST NOTE: because WE wrote this link into the data, good scores prove that
the pipeline works. They do not prove how it will do on real buyers.
"""
from datetime import date, timedelta

import numpy as np
from sqlalchemy import select

from . import config
from .database import (Action, Base, Buyer, DemoFuture, GstFiling, Invoice, Setting, Supplier, engine, today)
from .features import DIWALI
from .legal import payment_deadline
from .step1_ingest import gstin_check_char
from .step2_predict import MODEL_FILE, REPORT_FILE, score_invoices, train
from .step3_escalate import plan, run_daily
from .step4_collect import mark_paid

NAMES = """Sharma Textiles|Rao & Sons|Gupta Traders|Triveni Foods|Awadh Pharma Labs|Kaveri Electronics|Narmada Garments
Malwa Agro Mills|Deccan Auto Parts|Konkan Spices|Vindhya Ceramics|Yamuna Plastics|Satpura Furniture|Chambal Tools
Godavari Dairy|Nilgiri Tea House|Aravali Footwear|Sutlej Sports|Betwa Printers|Hooghly Jute Works|Tapti Chemicals
Mahanadi Steelware|Sabarmati Toys|Periyar Organics|Gomti Handicrafts|Kosi Seeds|Krishna Hardware|Tungabhadra Glass
Ganga Stationers|Beas Woollens|Luni Marbles|Jhelum Dry Fruits|Teesta Beverages|Pamba Rubber|Sone Cement Goods
Ken Leathercraft|Indravati Papers|Musi Cosmetics|Subarna Metals|Vaigai Matches""".replace("\n", "|").split("|")
INDUSTRIES = ["Textiles", "Food", "Pharma", "Electronics", "Auto parts"]
FIRST_DAY = date(2024, 7, 1)


def reset(db):
    """Delete everything and build the demo world again. Same seed = same world every time."""
    db.close()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    rng, now = np.random.default_rng(2026), config.DEMO_START
    db.add(Setting(key="today", value=now.isoformat()))
    db.add(Supplier(id=1, name="Sangam Packaging Works", udyam_number="UDYAM-UP-00-0000000", size="small",
                    is_trader=False, upi_id="sangampackaging@examplebank",
                    bank_details="Example Bank, A/c 000000000000, IFSC EXMP0000000"))

    months = [date(2024 + (m // 12), m % 12 + 1, 1) for m in range(0, 36)]      # Jan 2024 - Dec 2026
    all_buyers = []
    for i, name in enumerate(NAMES):
        habit = float(rng.normal(-1, 22))                 # usual days before (-) or after (+) the deadline
        if i < 3:
            habit = [26, -9, -20][i]                      # the three buyers from the pitch deck
        industry_no = int(rng.integers(0, len(INDUSTRIES)))
        habit += [10, -4, -8, 0, 6][industry_no]          # some industries pay slower
        company = bool(rng.random() < 0.4) and i >= 3
        # "DEMO..." is not a real PAN, so these GSTINs belong to nobody
        first14 = f"09DEM{'C' if company else 'F'}X{i:04d}X1Z"
        buyer = Buyer(name=name, gstin=first14 + gstin_check_char(first14), industry=INDUSTRIES[industry_no],
                      is_company=company, phone=f"+91 00000 {i:05d}", email=f"accounts{i + 1}@example.com",
                      language="hi" if rng.random() < 0.4 else "en")
        db.add(buyer)
        db.flush()
        stress, by_month = 0.0, {}
        for m in months:                                  # stress drifts slowly from month to month
            stress = 0.85 * stress + float(rng.normal(0, 0.55))
            by_month[m] = stress
            due = (m + timedelta(days=32)).replace(day=20)
            late = max(0, round(float(rng.normal(-3 + 0.16 * habit + 7 * stress, 4))))
            if due <= now:
                db.add(GstFiling(buyer_id=buyer.id, due_on=due, days_late=late))
        all_buyers.append((buyer, habit, by_month, float(rng.lognormal(10.35, 0.5)), rng.random() < 0.65,
                           int(rng.choice([30, 45, 45, 60])), FIRST_DAY if i < 37 else now - timedelta(days=20 + i)))
    db.flush()

    number, day = 1000, FIRST_DAY
    while day <= now:
        for _ in range(rng.poisson(3.6) if day.weekday() < 6 else 0):
            buyer, habit, by_month, usual, agreement, agreed, joined = all_buyers[int(rng.integers(0, 40))]
            if day < joined:
                continue
            number += 1
            size = float(rng.lognormal(0, 0.45))
            taxable = round(usual * size, 2)
            deadline = payment_deadline(day, agreement, agreed)
            disputed = bool(rng.random() < 0.03)
            festival = min(abs((day - d).days) for d in DIWALI) < 20
            delay = (habit + 13 * by_month[day.replace(day=1)] + 9 * np.log(size) + (8 if festival else 0)
                     + (7 if day.month in (3, 6, 9, 12) else 0) + (30 if disputed else 0)
                     + (0 if agreement else 8) + float(rng.normal(0, 13)))
            if delay > 0:
                delay *= 3.7                              # once a deadline is missed, it slips a lot
            pays_on = max(day + timedelta(days=1), deadline + timedelta(days=round(float(delay))))
            invoice = Invoice(number=f"SPW-{number}", buyer_id=buyer.id, accepted_on=day,
                              amount=round(taxable * 1.18, 2), taxable_value=taxable, written_agreement=agreement,
                              agreed_days=agreed if agreement else 0, deadline=deadline, disputed=disputed,
                              paid_on=pays_on if pays_on <= now else None, reasons=[])
            db.add(invoice)
            if pays_on > now:
                db.flush()
                db.add(DemoFuture(invoice_id=invoice.id, pays_on=pays_on))
        day += timedelta(days=1)
    db.commit()

    # A dispute that is over doesn't matter any more, but open ones pause the follow-ups.
    # The bundled model matches the deterministic demo data; retrain only when it is unavailable.
    if not MODEL_FILE.exists() or not REPORT_FILE.exists():
        train(db, now)
    recent = select(Invoice.id).where(Invoice.accepted_on >= now - timedelta(days=300))
    score_invoices(db, list(db.scalars(recent)))
    _old_followups(db, now)
    run_daily(db)


def _old_followups(db, now):
    """Pretend steps that fell due over a week ago were already handled, so the inbox starts tidy."""
    for invoice in db.scalars(select(Invoice).where(Invoice.paid_on.is_(None), Invoice.disputed.is_(False))):
        for s in plan(invoice):
            if s["on"] < now - timedelta(days=7):
                db.add(Action(invoice=invoice, step=s["step"], channel=s["channel"], status="sent",
                              created_on=s["on"], decided_on=s["on"], message="(sent before the demo starts)",
                              note="Demo history"))
    db.commit()


def advance(db, days: int) -> dict:
    """Move the demo calendar. Each day: money arrives first, then follow-ups run."""
    total = {"paid": 0, "sent": 0, "waiting": 0, "failed": 0}
    for _ in range(days):
        now = today(db) + timedelta(days=1)
        db.get(Setting, "today").value = now.isoformat()
        for f in db.scalars(select(DemoFuture).where(DemoFuture.pays_on <= now)).all():
            mark_paid(db, db.get(Invoice, f.invoice_id), now)
            total["paid"] += 1
        db.commit()
        for key, value in run_daily(db).items():
            total[key] += value
    return total
