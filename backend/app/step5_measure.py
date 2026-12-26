"""STEP 5 - MEASURE: is the money really coming in faster?

DSO (days sales outstanding) = unpaid bills / sales of the last 90 days x 90
Plain meaning: "on average, how many days of sales are stuck with buyers?"
"""
from datetime import timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
from sqlalchemy import select

from . import config
from .database import Invoice
from .step3_escalate import plan

# ASSUMPTIONS, not measurements: the chance that a buyer pays within 5 days of each step.
# Replace them with real numbers after a pilot.
RESPONSE = {
    "cautious":   {"pay_link": 0.02, "nudge": 0.05, "tax_note": 0.10, "recourse": 0.10},
    "expected":   {"pay_link": 0.05, "nudge": 0.10, "tax_note": 0.20, "recourse": 0.20},
    "optimistic": {"pay_link": 0.08, "nudge": 0.18, "tax_note": 0.30, "recourse": 0.35},
}
REPLAY_WEEKS = 12


def load(db) -> pd.DataFrame:
    df = pd.read_sql(select(Invoice.id, Invoice.accepted_on, Invoice.deadline, Invoice.paid_on, Invoice.amount,
                            Invoice.risk, Invoice.disputed), db.connection())
    for c in ("accepted_on", "deadline", "paid_on"):
        df[c] = pd.to_datetime(df[c])
    return df


def dso(df, on, paid="paid_on") -> float:
    on = pd.Timestamp(on)
    raised = df["accepted_on"] <= on
    unpaid = raised & ~(df[paid] <= on)
    sales = df.loc[raised & (df["accepted_on"] > on - pd.Timedelta(days=90)), "amount"].sum()
    return round(float(df.loc[unpaid, "amount"].sum() / sales * 90), 1) if sales else 0.0


def paid_in_window(df, start, end, paid="paid_on") -> float:
    """Of the bills whose deadline fell in this period, what share was paid in time?"""
    x = df[(df["deadline"] > pd.Timestamp(start)) & (df["deadline"] <= pd.Timestamp(end))]
    return round(float((x[paid] <= x["deadline"]).mean()), 3) if len(x) else 0.0


def cash_released(yearly_sales, days_saved) -> dict:
    cash = yearly_sales / 365 * days_saved
    return {"cash": round(cash), "interest_saved": round(cash * config.BORROWING_COST)}


def yearly_sales(df, today) -> float:
    now = pd.Timestamp(today)
    return float(df.loc[(df["accepted_on"] > now - pd.Timedelta(days=365)) & (df["accepted_on"] <= now), "amount"].sum())


def replay(db, today, level="expected") -> dict:
    """What if Dues45 had been switched on 12 weeks ago?

    Both lines use the SAME real invoices. 'without' keeps the true payment dates.
    'with' lets a buyer pay earlier if they respond to one of our steps.
    """
    df = load(db)
    start = pd.Timestamp(today - timedelta(weeks=REPLAY_WEEKS))
    chance, rng = RESPONSE[level], np.random.default_rng(45)
    df["with"] = df["paid_on"]
    for i, x in enumerate(df.itertuples()):
        dice = rng.random((4, 2))                          # same dice at every level
        if x.paid_on <= start or x.disputed:
            continue
        invoice = SimpleNamespace(risk=None if pd.isna(x.risk) else x.risk,
                                  accepted_on=x.accepted_on.date(), deadline=x.deadline.date())
        steps = [(s["step"], pd.Timestamp(s["on"])) for s in plan(invoice)]
        old = [s for s in steps if s[1] < start]
        steps = [s for s in steps if s[1] >= start]
        if old:                                            # backlog on day one: send the latest missed step
            steps.insert(0, (old[-1][0], start))
        for (step, on), (luck, delay) in zip(steps, dice):
            if x.paid_on <= on:
                break                                      # already paid by itself
            if luck < chance[step]:
                pays = on + pd.Timedelta(days=1 + int(delay * 5))
                if pd.isna(x.paid_on) or pays < x.paid_on:
                    df.iat[i, df.columns.get_loc("with")] = pays
                break

    weeks = [start + pd.Timedelta(weeks=w) for w in range(REPLAY_WEEKS + 1)]
    line = [{"week": w, "without": dso(df, d), "with": dso(df, d, "with")} for w, d in enumerate(weeks)]
    saved = round(line[-1]["without"] - line[-1]["with"], 1)
    return {
        "level": level, "assumptions": chance, "line": line, "days_saved": saved,
        "window_without": paid_in_window(df, start, today), "window_with": paid_in_window(df, start, today, "with"),
        **cash_released(yearly_sales(df, today), saved),
    }
