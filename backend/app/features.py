"""STEP 2a - FEATURES: turn each invoice into a row of numbers the model can read.

GOLDEN RULE: a feature may only use facts known ON THE INVOICE DATE.
Using later facts is called "data leakage". The model then looks brilliant in
testing and fails in real life, because in real life the future is not known.

The SAME function is used for training and for live scoring, so the two can
never drift apart.
"""
from datetime import date

import numpy as np
import pandas as pd

FEATURES = [
    "past_late_rate", "past_avg_days_late", "recent_days_late", "open_overdue", "past_invoices",
    "past_dispute_rate", "gst_late_6m", "gst_avg_delay", "amount_vs_usual",
    "written_agreement", "allowed_days", "month", "quarter_end", "days_to_diwali",
]
# +1: when this goes up, risk may only go up. -1: only down. 0: free to learn.
# WHY: it stops silly explanations such as "safer because it files GST late".
DIRECTION = {
    "past_late_rate": 1, "past_avg_days_late": 1, "recent_days_late": 1, "open_overdue": 1,
    "past_dispute_rate": 1, "gst_late_6m": 1, "gst_avg_delay": 1, "allowed_days": -1,
}
DIWALI = [date(2024, 10, 31), date(2025, 10, 20), date(2026, 11, 8), date(2027, 10, 29)]
PRIOR_STRENGTH = 5   # a new buyer starts with 5 "imaginary" invoices at the industry average


def build_features(invoices: pd.DataFrame, gst: pd.DataFrame, only_ids=None) -> pd.DataFrame:
    """invoices: id, buyer_id, industry, accepted_on, deadline, paid_on, amount, agreed..., disputed
    gst: buyer_id, due_on, days_late.  only_ids: build rows for these invoices only."""
    inv = invoices.sort_values(["accepted_on", "id"]).copy()
    for col in ("accepted_on", "deadline", "paid_on"):
        inv[col] = pd.to_datetime(inv[col])
    gst = gst.copy()
    gst["due_on"] = pd.to_datetime(gst["due_on"])
    gst["filed_on"] = gst["due_on"] + pd.to_timedelta(gst["days_late"], unit="D")
    history = {k: g for k, g in inv.groupby("buyer_id")}
    by_industry = {k: g for k, g in inv.groupby("industry")}
    filings = {k: g for k, g in gst.groupby("buyer_id")}
    wanted = inv if only_ids is None else inv[inv["id"].isin(set(only_ids))]

    rows = []
    for x in wanted.itertuples():
        now = x.accepted_on
        # ---- what we knew about this buyer on that day
        past = history[x.buyer_id]
        past = past[past["accepted_on"] < now]
        late, known = _late_as_known_on(past, now)
        settled = past[past["paid_on"] < now]
        days_late = (settled["paid_on"] - settled["deadline"]).dt.days
        unpaid = past[~(past["paid_on"] < now)]

        # ---- blend with the industry average, so new buyers get a sensible start
        peers = by_industry[x.industry]
        peers = peers[peers["accepted_on"] < now]
        peer_late, peer_known = _late_as_known_on(peers, now)
        industry_rate = peer_late.sum() / peer_known.sum() if peer_known.sum() else 0.5
        late_rate = (late.sum() + PRIOR_STRENGTH * industry_rate) / (known.sum() + PRIOR_STRENGTH)

        # ---- GST returns whose due date fell in the last 6 months
        g = filings.get(x.buyer_id)
        gst_late = gst_delay = np.nan                     # NaN = "we don't know"
        if g is not None:
            g = g[(g["due_on"] < now) & (g["due_on"] >= now - pd.Timedelta(days=183))]
            if len(g):
                # a return not filed yet is late by the days passed SO FAR
                seen_delay = np.minimum(g["days_late"], (now - g["due_on"]).dt.days)
                gst_late, gst_delay = float((seen_delay > 0).sum()), float(seen_delay.mean())

        d = now.date()
        rows.append({
            "id": x.id,
            "past_late_rate": late_rate,
            "past_avg_days_late": days_late.mean() if len(settled) else np.nan,
            "recent_days_late": days_late.tail(3).mean() if len(settled) else np.nan,
            "open_overdue": int((unpaid["deadline"] < now).sum()),
            "past_invoices": len(past),
            "past_dispute_rate": past.loc[known, "disputed"].mean() if known.any() else 0.0,
            "gst_late_6m": gst_late,
            "gst_avg_delay": gst_delay,
            "amount_vs_usual": x.amount / past["amount"].median() if len(past) else 1.0,
            "written_agreement": int(x.written_agreement),
            "allowed_days": (x.deadline - x.accepted_on).days,
            "month": d.month,
            "quarter_end": int(d.month in (3, 6, 9, 12)),
            "days_to_diwali": min(abs((d - f).days) for f in DIWALI),
        })
    return pd.DataFrame(rows, columns=["id"] + FEATURES)


def _late_as_known_on(past: pd.DataFrame, now):
    """Which past invoices did we already KNOW to be late (or in time) on day `now`?"""
    deadline_passed = past["deadline"] < now
    paid = past["paid_on"] < now
    paid_in_time = paid & (past["paid_on"] <= past["deadline"])
    late = deadline_passed & ~paid_in_time
    return late, late | paid_in_time


def add_labels(invoices: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """The answer we want to predict: late = 1 / in time = 0. Undecided rows are dropped."""
    inv = invoices.copy()
    deadline, paid = pd.to_datetime(inv["deadline"]), pd.to_datetime(inv["paid_on"])
    late, known = _late_as_known_on(
        pd.DataFrame({"deadline": deadline, "paid_on": paid}), pd.Timestamp(as_of))
    inv["late"] = late.astype(int)
    return inv.loc[known, ["id", "accepted_on", "deadline", "late"]]
