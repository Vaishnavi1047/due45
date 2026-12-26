from datetime import date

import pytest

from app import config, legal


def test_deadline_is_15_days_without_agreement_and_never_above_45():
    d = date(2026, 12, 1)
    assert legal.payment_deadline(d, False, 90) == date(2026, 12, 16)
    assert legal.payment_deadline(d, True, 30) == date(2026, 12, 31)
    assert legal.payment_deadline(d, True, 90) == date(2027, 1, 15)


def test_late_but_before_31_march_does_not_move_the_deduction():
    accepted = date(2026, 6, 1)
    assert legal.deduction_safe_until(accepted, legal.payment_deadline(accepted, True, 45)) == date(2027, 3, 31)


def test_march_bill_is_safe_until_its_own_deadline_in_april():
    accepted = date(2027, 3, 10)
    assert legal.deduction_safe_until(accepted, date(2027, 4, 24)) == date(2027, 4, 24)


def test_interest_by_hand(monkeypatch):
    monkeypatch.setattr(config, "BANK_RATES", [(date(2020, 1, 1), 6.25)])     # 3 x 6.25 = 18.75%
    deadline = date(2026, 1, 1)
    assert legal.statutory_interest(100_000, deadline, deadline) == 0
    # month 1: 100000 x 18.75% / 12 = 1562.50
    assert legal.statutory_interest(100_000, deadline, date(2026, 1, 31)) == 1562.50
    # month 2 is charged on 101562.50, because interest is compounded
    assert legal.statutory_interest(100_000, deadline, date(2026, 3, 2)) == pytest.approx(3149.41, abs=0.01)


def test_bank_rate_changes_with_the_date():
    assert legal.bank_rate_on(date(2026, 12, 3)) == 5.75
    assert legal.bank_rate_on(date(2026, 12, 4)) == 6.25


def test_who_is_covered():
    assert legal.supplier_is_covered("micro", False) and legal.supplier_is_covered("small", False)
    assert not legal.supplier_is_covered("medium", False)
    assert not legal.supplier_is_covered("small", True)
