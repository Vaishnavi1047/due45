"""The most important ML test: the future must not leak into the features."""
from datetime import date

import pandas as pd

from app.features import FEATURES, add_labels, build_features


def table(rows):
    return pd.DataFrame([dict(id=i, buyer_id=1, industry="Food", amount=1000.0, written_agreement=True, disputed=False,
                              accepted_on=a, deadline=d, paid_on=p) for i, (a, d, p) in enumerate(rows, 1)])


def test_changing_the_future_does_not_change_todays_features():
    gst = pd.DataFrame({"buyer_id": [1, 1], "due_on": [date(2026, 2, 20), date(2026, 3, 20)], "days_late": [40, 40]})
    history = [(date(2026, 1, 1), date(2026, 1, 31), date(2026, 2, 5)), (date(2026, 2, 1), date(2026, 3, 3), None)]
    now = (date(2026, 3, 10), date(2026, 4, 9), None)
    before = build_features(table(history + [now]), gst, [3])

    history[1] = (history[1][0], history[1][1], date(2026, 6, 1))                       # paid later on
    now = (now[0], now[1], date(2026, 8, 1))                                            # its own answer
    later = (date(2026, 5, 1), date(2026, 5, 31), date(2026, 9, 1))                     # a later invoice
    gst2 = pd.concat([gst.assign(days_late=[90, 5]), pd.DataFrame(
        {"buyer_id": [1], "due_on": [date(2026, 4, 20)], "days_late": [60]})])
    after = build_features(table(history + [now, later]), gst2, [3])
    pd.testing.assert_frame_equal(before[FEATURES], after[FEATURES])


def test_undecided_invoices_are_not_used_for_training():
    labels = add_labels(table([
        (date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 20)),    # in time
        (date(2026, 1, 1), date(2026, 1, 31), None),                 # late
        (date(2026, 3, 1), date(2026, 3, 31), None),                 # we can't know yet
    ]), date(2026, 3, 10))
    assert labels.set_index("id")["late"].to_dict() == {1: 0, 2: 1}


def test_model_report(client):
    r = client.get("/api/model").json()
    assert r["auc"] > 0.75
    assert all(abs(c["predicted"] - c["actual"]) < 0.2 for c in r["calibration"])
