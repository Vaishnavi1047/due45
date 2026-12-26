"""STEP 1 - INGEST: turn an invoice file into clean rows in the database.

IN : a CSV from Excel, Tally or any billing app
OUT: Buyer and Invoice rows, plus a clear message for every row we refused
"""
import io
import re

import pandas as pd
from sqlalchemy import select

from .config import GST_RATE
from .database import Buyer, Invoice
from .legal import payment_deadline

# Every app names its columns differently. Left: our name. Right: names we accept.
COLUMN_NAMES = {
    "invoice_no": ["invoice_no", "invoice number", "voucher no.", "voucher no", "bill no"],
    "date": ["date", "invoice date", "accepted_on", "bill date"],
    "buyer": ["buyer", "party name", "party's name", "particulars", "customer"],
    "gstin": ["gstin", "gstin/uin", "party gstin", "gst no"],
    "amount": ["amount", "gross total", "invoice amount", "bill amount"],
    "taxable_value": ["taxable_value", "taxable value", "value"],
    "agreed_days": ["agreed_days", "credit days", "credit period"],
    "phone": ["phone", "mobile"],
    "email": ["email", "e-mail"],
    "industry": ["industry"],
    "paid_on": ["paid_on", "payment date"],
}
REQUIRED = ["invoice_no", "date", "buyer", "gstin", "amount"]
GSTIN_PATTERN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    """The 15th GSTIN character is calculated from the first 14, so typos are caught."""
    total = 0
    for i, ch in enumerate(first14):
        product = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _CHARS[(36 - total % 36) % 36]


def gstin_is_valid(gstin: str) -> bool:
    return bool(GSTIN_PATTERN.match(gstin)) and gstin_check_char(gstin[:14]) == gstin[14]


def _parse_date(text: str):
    """2026-12-05 is year-first. Everything else is read the Indian way, day first."""
    year_first = bool(re.match(r"^\d{4}-", text))
    return pd.to_datetime(text, dayfirst=not year_first).date()


def _parse_money(text: str) -> float:
    return round(float(re.sub(r"[₹,\s]", "", text)), 2)


def import_csv(db, content: bytes, today) -> dict:
    try:
        table = pd.read_csv(io.BytesIO(content), dtype=str, encoding="utf-8-sig").fillna("")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        raise ValueError("This file could not be read. Save it as 'CSV UTF-8' and try again.")

    # 1. Rename the file's columns to our names
    rename = {}
    for ours, accepted in COLUMN_NAMES.items():
        for column in table.columns:
            if column.strip().lower() in accepted and ours not in rename.values():
                rename[column] = ours
    table = table.rename(columns=rename)
    missing = [c for c in REQUIRED if c not in table.columns]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))

    # 2. Check rows one by one. A bad row is reported; good rows still go in.
    known = set(db.scalars(select(Invoice.number)))
    added, errors = 0, []
    for line, row in enumerate(table.to_dict("records"), start=2):   # line 1 = headings
        row = {k: str(v).strip() for k, v in row.items()}
        try:
            number, gstin = row["invoice_no"], row["gstin"].upper()
            if not number:
                raise ValueError("invoice number is empty")
            if number in known:
                raise ValueError(f"invoice {number} is already in Dues45")
            if not gstin_is_valid(gstin):
                raise ValueError(f"GSTIN {gstin or '(empty)'} is not valid")
            amount = _parse_money(row["amount"])
            if not 0 < amount < 1e12:
                raise ValueError("amount must be more than zero")
            accepted_on = _parse_date(row["date"])
            if accepted_on > today:
                raise ValueError("invoice date is in the future")
            paid_on = _parse_date(row["paid_on"]) if row.get("paid_on") else None
            if paid_on and not accepted_on <= paid_on <= today:
                raise ValueError("payment date must be between the invoice date and today")
            agreed = int(row["agreed_days"]) if row.get("agreed_days") else 0
            taxable = _parse_money(row["taxable_value"]) if row.get("taxable_value") else amount / (1 + GST_RATE)
        except ValueError as problem:
            errors.append({"line": line, "problem": str(problem)})
            continue

        buyer = db.scalar(select(Buyer).where(Buyer.gstin == gstin))
        if buyer is None:
            buyer = Buyer(
                name=row["buyer"], gstin=gstin, industry=row.get("industry") or "Other",
                # 6th GSTIN character = 4th PAN character. "C" means company.
                is_company=gstin[5] == "C",
                phone=row.get("phone", ""), email=row.get("email", ""), language="en",
            )
            db.add(buyer)
            db.flush()
        db.add(Invoice(
            number=number, buyer_id=buyer.id, accepted_on=accepted_on, amount=amount,
            taxable_value=round(taxable, 2), written_agreement=agreed > 0, agreed_days=agreed,
            deadline=payment_deadline(accepted_on, agreed > 0, agreed), paid_on=paid_on, reasons=[],
        ))
        known.add(number)
        added += 1
    db.commit()
    return {"added": added, "errors": errors}
