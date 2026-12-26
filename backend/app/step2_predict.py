"""STEP 2 - PREDICT: how likely is each invoice to miss its deadline, and why?

IN : invoice history + GST filing history
OUT: a risk from 0 to 1 on each invoice, plus the top reasons in plain words
"""
import json
from datetime import timedelta

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sqlalchemy import select

from . import config
from .database import Buyer, GstFiling, Invoice
from .features import DIRECTION, FEATURES, add_labels, build_features

MODEL_FILE = config.STORAGE / "late_payment_model.txt"
REPORT_FILE = config.STORAGE / "model_report.json"     # calibration numbers + test scores

SETTINGS = dict(
    n_estimators=250, learning_rate=0.03,   # many small careful steps
    num_leaves=12, min_child_samples=40,    # small trees, so it can't memorise buyers
    subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
    reg_lambda=5.0, random_state=45, verbose=-1, n_jobs=2,
    monotone_constraints=[DIRECTION.get(f, 0) for f in FEATURES],
)


# ---------------------------------------------------------------- training
def load_tables(db):
    inv = pd.read_sql(
        select(Invoice.id, Invoice.buyer_id, Buyer.industry, Invoice.accepted_on, Invoice.deadline,
               Invoice.paid_on, Invoice.amount, Invoice.written_agreement, Invoice.disputed)
        .join(Buyer), db.connection())
    gst = pd.read_sql(select(GstFiling.buyer_id, GstFiling.due_on, GstFiling.days_late), db.connection())
    return inv, gst


def train(db, today) -> dict:
    """Train on the past, tune on the middle, test on the most recent part.

        |------ train ------|-- calibrate --|---- test ----|  today
    """
    inv, gst = load_tables(db)
    labels = add_labels(inv, today)
    if len(labels) < 500 or labels["late"].nunique() < 2:
        raise ValueError("Need at least 500 finished invoices, some late and some in time, to train.")
    data = build_features(inv, gst, labels["id"]).merge(labels, on="id")
    data["accepted_on"], data["deadline"] = pd.to_datetime(data["accepted_on"]), pd.to_datetime(data["deadline"])

    # Leave out the last 45 days: there, only quick payers have an answer yet,
    # which would make the test period look better than it really was.
    end = pd.Timestamp(today - timedelta(days=46))
    data = data[data["accepted_on"] <= end]
    test_start = data["accepted_on"].quantile(0.80)
    calib_start = data["accepted_on"].quantile(0.65)
    # A row may train the model only if its answer was known before the next block starts.
    train_rows = data[data["deadline"] < calib_start]
    calib_rows = data[(data["accepted_on"] >= calib_start) & (data["deadline"] < test_start)]
    test_rows = data[data["accepted_on"] >= test_start]

    model = lgb.LGBMClassifier(**SETTINGS).fit(train_rows[FEATURES], train_rows["late"])

    # Calibration: make "40%" really mean 40 out of 100. Two numbers, a and b.
    raw = model.predict(calib_rows[FEATURES], raw_score=True).reshape(-1, 1)
    platt = LogisticRegression().fit(raw, calib_rows["late"])
    a, b = float(platt.coef_[0][0]), float(platt.intercept_[0])

    p = _sigmoid(a * model.predict(test_rows[FEATURES], raw_score=True) + b)
    y = test_rows["late"].to_numpy()
    simple = test_rows["past_late_rate"].to_numpy()    # rule of thumb: "late before = late again"
    report = {
        "a": a, "b": b, "trained_on": today.isoformat(),
        "rows": {"train": len(train_rows), "calibrate": len(calib_rows), "test": len(test_rows)},
        "test_period": [str(test_rows["accepted_on"].min().date()), str(test_rows["accepted_on"].max().date())],
        "late_share": round(float(y.mean()), 3),
        "auc": round(float(roc_auc_score(y, p)), 3),
        "pr_auc": round(float(average_precision_score(y, p)), 3),
        "brier": round(float(brier_score_loss(y, p)), 3),
        "simple_rule": {
            "auc": round(float(roc_auc_score(y, simple)), 3),
            "pr_auc": round(float(average_precision_score(y, simple)), 3),
            "brier": round(float(brier_score_loss(y, simple)), 3),
        },
        "calibration": _calibration_table(y, p),
        "importance": _importance(model.booster_, test_rows),
    }
    model.booster_.save_model(str(MODEL_FILE))
    REPORT_FILE.write_text(json.dumps(report, indent=2))
    return report


def _calibration_table(y, p, bins=5):
    """Group test invoices by predicted risk, then compare with what happened."""
    out = []
    for i in range(bins):
        inside = (p >= i / bins) & ((p < (i + 1) / bins) if i < bins - 1 else (p <= 1))
        if inside.sum() >= 10:
            out.append({"predicted": round(float(p[inside].mean()), 3),
                        "actual": round(float(y[inside].mean()), 3), "count": int(inside.sum())})
    return out


def _importance(booster, rows):
    shap = np.abs(booster.predict(rows[FEATURES], pred_contrib=True)[:, :-1]).mean(axis=0)
    order = np.argsort(-shap)[:8]
    return [{"feature": LABELS[FEATURES[i]], "value": round(float(shap[i]), 3)} for i in order]


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


# ----------------------------------------------------------------- scoring
def score_invoices(db, ids=None) -> int:
    """Give a risk and reasons to the given invoices (default: all unpaid ones)."""
    if ids is None:
        ids = list(db.scalars(select(Invoice.id).where(Invoice.paid_on.is_(None))))
    if not ids or not MODEL_FILE.exists():
        return 0
    booster = lgb.Booster(model_file=str(MODEL_FILE))
    report = read_report()
    inv, gst = load_tables(db)
    X = build_features(inv, gst, ids)
    risk = _sigmoid(report["a"] * booster.predict(X[FEATURES], raw_score=True) + report["b"])
    # pred_contrib=True returns exact SHAP values: how much each feature pushed the score
    shap = booster.predict(X[FEATURES], pred_contrib=True)[:, :-1] * report["a"]
    for i, row in enumerate(X.to_dict("records")):
        invoice = db.get(Invoice, int(row["id"]))
        invoice.risk = round(float(risk[i]), 4)
        invoice.reasons = _reasons(row, shap[i])
    db.commit()
    return len(X)


def read_report() -> dict:
    return json.loads(REPORT_FILE.read_text()) if REPORT_FILE.exists() else {}


def band(risk: float | None) -> str:
    if risk is None:
        return "unknown"
    return "low" if risk < config.LOW_RISK_BELOW else "high" if risk >= config.HIGH_RISK_FROM else "medium"


# ------------------------------------------------- SHAP numbers -> plain words
LABELS = {
    "past_late_rate": "Past late rate", "past_avg_days_late": "Average days late",
    "recent_days_late": "Last 3 payments", "open_overdue": "Other overdue bills",
    "past_invoices": "Length of history", "past_dispute_rate": "Past disputes",
    "gst_late_6m": "Late GST returns", "gst_avg_delay": "GST filing delay",
    "amount_vs_usual": "Order size vs usual", "written_agreement": "Written agreement",
    "allowed_days": "Days allowed", "month": "Month", "quarter_end": "Quarter end",
    "days_to_diwali": "Festival timing",
}


def _describe(name, v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return f"{LABELS[name]}: no data yet"
    plural = "" if round(v) == 1 else "s"
    return {
        "past_late_rate": f"Expected late rate from its history and industry is {v:.0%}",
        "past_avg_days_late": f"Pays {abs(v):.0f} days {'after' if v > 0 else 'before'} the deadline on average",
        "recent_days_late": f"Last 3 payments came {abs(v):.0f} days {'after' if v > 0 else 'before'} the deadline",
        "open_overdue": f"Had {v:.0f} other bill{plural} overdue when this was raised" if v else "Had no other overdue bills",
        "past_invoices": f"{v:.0f} earlier invoice{plural} on record",
        "past_dispute_rate": f"Disputed {v:.0%} of earlier invoices",
        "gst_late_6m": f"Filed GST late in {v:.0f} of the last 6 months",
        "gst_avg_delay": f"Files GST {v:.0f} day{plural} late on average",
        "amount_vs_usual": f"This bill is {v:.1f}x its usual size",
        "written_agreement": "Written agreement on file" if v else "No written agreement on file",
        "allowed_days": f"Has {v:.0f} days to pay by law",
        "month": "Time of year",
        "quarter_end": "Raised in a quarter-end month" if v else "Not a quarter-end month",
        "days_to_diwali": f"Raised {v:.0f} day{plural} from Diwali",
    }[name]


def _reasons(row, shap) -> list:
    """The 4 strongest pushes, up or down."""
    order = np.argsort(-np.abs(shap))[:4]
    return [{"text": _describe(FEATURES[i], row[FEATURES[i]]), "push": round(float(shap[i]), 3)} for i in order]
