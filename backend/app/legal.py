"""The law, as small pure functions. No AI and no database in this file.

WHY SEPARATE: a legal number must be exact and explainable, so it is plain
arithmetic that a CA can check line by line. AI is used only to PREDICT.
"""
from datetime import date, timedelta

from . import config

NO_AGREEMENT_DAYS = 15
MAX_AGREEMENT_DAYS = 45


def allowed_days(written_agreement: bool, agreed_days: int) -> int:
    """MSMED Act s.15: 15 days without a written agreement, else what was agreed, max 45."""
    if not written_agreement:
        return NO_AGREEMENT_DAYS
    return max(0, min(agreed_days, MAX_AGREEMENT_DAYS))


def payment_deadline(accepted_on: date, written_agreement: bool, agreed_days: int) -> date:
    return accepted_on + timedelta(days=allowed_days(written_agreement, agreed_days))


def supplier_is_covered(size: str, is_trader: bool) -> bool:
    """Only micro and small makers / service providers. If False, all legal text is switched off."""
    return size in ("micro", "small") and not is_trader


def financial_year_end(d: date) -> date:
    """31 March that closes the tax year containing d."""
    return date(d.year if d.month <= 3 else d.year + 1, 3, 31)


def deduction_safe_until(accepted_on: date, deadline: date) -> date:
    """Last day the buyer can pay WITHOUT the tax deduction moving to a later year.

    Missing the deadline makes the bill deductible in the year it is PAID.
    If it is still paid by 31 March, that is the same year, so nothing moves.
    That is why the answer is the LATER of the deadline and 31 March.
    """
    return max(deadline, financial_year_end(accepted_on))


def bank_rate_on(d: date) -> float:
    rate = config.BANK_RATES[0][1]
    for start, value in config.BANK_RATES:
        if start <= d:
            rate = value
    return rate


def statutory_interest(principal: float, deadline: date, until: date) -> float:
    """MSMED Act s.16: compound interest, monthly rests, 3 x RBI Bank Rate.

    Runs from the day after the deadline. We go in 30-day "months" and use the
    Bank Rate in force when each month starts. The last part-month is pro-rated.
    """
    days_late = (until - deadline).days
    if days_late <= 0:
        return 0.0
    balance, month_start = principal, deadline + timedelta(days=1)
    while days_late > 0:
        days = min(30, days_late)
        yearly_rate = 3 * bank_rate_on(month_start) / 100
        balance += balance * (yearly_rate / 12) * (days / 30)
        month_start += timedelta(days=days)
        days_late -= days
    return round(balance - principal, 2)


def buyer_cost(invoice, today: date) -> dict:
    """What paying late costs the buyer. This is the heart of the product."""
    safe_until = deduction_safe_until(invoice.accepted_on, invoice.deadline)
    month_late = invoice.deadline + timedelta(days=30)
    return {
        "deadline": invoice.deadline,
        "days_left": (invoice.deadline - today).days,
        "allowed_days": (invoice.deadline - invoice.accepted_on).days,
        "interest_rate": round(3 * bank_rate_on(today), 2),
        "interest_so_far": statutory_interest(invoice.amount, invoice.deadline, today),
        "interest_if_30_days_late": statutory_interest(invoice.amount, invoice.deadline, month_late),
        "deduction_at_stake": round(invoice.taxable_value),
        "tax_brought_forward": round(invoice.taxable_value * config.BUYER_TAX_RATE),
        "deduction_safe_until": safe_until,
        "deduction_moved": today > safe_until,
        # Companies report dues unpaid beyond 45 days in half-yearly form MSME-1
        "msme1_applies": invoice.buyer.is_company and (today - invoice.accepted_on).days > 45,
    }
