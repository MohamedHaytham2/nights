"""Train the cancellation model and write the numbers the page reports.

Split is by time, not at random: everything before 2017 trains, 2017 tests.
That is the only honest split for a booking that arrives over a year.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).parent
CSV = ROOT / "hotels.csv"

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

CATS = ["hotel", "meal", "market_segment", "distribution_channel", "deposit_type",
        "customer_type", "reserved_room_type", "assigned_room_type"]

NUMS = ["lead_time", "stays_in_weekend_nights", "stays_in_week_nights", "adults",
        "children", "babies", "previous_cancellations", "previous_bookings_not_canceled",
        "booking_changes", "days_in_waiting_list", "adr", "required_car_parking_spaces",
        "total_of_special_requests", "is_repeated_guest", "arrival_month_num",
        "total_nights", "total_guests"]


def load() -> pd.DataFrame:
    df = pd.read_csv(CSV)
    df["children"] = df["children"].fillna(0)
    df["country"] = df["country"].fillna("UNK")
    df["agent"] = df["agent"].fillna(0)
    df["arrival_month_num"] = df["arrival_date_month"].map({m: i + 1 for i, m in enumerate(MONTHS)})
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["revenue"] = df["adr"] * df["total_nights"]
    return df


def main() -> None:
    df = load()
    df["is_canceled"] = df["is_canceled"].astype(int)

    train = df[df["arrival_date_year"] < 2017]
    test = df[df["arrival_date_year"] == 2017]

    X = CATS + NUMS
    X_clean = [c for c in X if c != "deposit_type"]

    def fit(cols):
        m = HistGradientBoostingClassifier(
            max_iter=400, learning_rate=0.06, max_leaf_nodes=31,
            categorical_features=[cols.index(c) for c in CATS if c in cols], random_state=7,
        )
        m.fit(train[cols], train["is_canceled"])
        return m

    model = fit(X)
    clean = fit(X_clean)
    p = model.predict_proba(test[X])[:, 1]
    p_clean = clean.predict_proba(test[X_clean])[:, 1]

    y = test["is_canceled"].to_numpy()
    auc = roc_auc_score(y, p)
    ap = average_precision_score(y, p)

    # the operational question: if the desk watches the riskiest tenth, what does it catch?
    k = max(1, int(round(0.10 * len(test))))
    order = np.argsort(-p)[:k]
    caught = int(y[order].sum())
    cancelled_total = int(y.sum())
    revenue_at_risk = float(test["revenue"].to_numpy()[order].sum())
    revenue_lost_top = float(test["revenue"].to_numpy()[order][y[order] == 1].sum())
    base_rate = float(y.mean())
    lift = (caught / k) / base_rate if base_rate else 0.0

    auc_clean = roc_auc_score(y, p_clean)
    ap_clean = average_precision_score(y, p_clean)
    order_c = np.argsort(-p_clean)[:k]
    caught_c = int(y[order_c].sum())
    nonrefund = df[df["deposit_type"] == "Non Refund"]
    nr_rows = int(len(nonrefund))
    nr_cancel_pct = round(100 * float(nonrefund["is_canceled"].mean()), 1) if nr_rows else 0.0

    results = {
        "rows": int(len(df)),
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "test_period": "2017",
        "cancel_rate_pct": round(100 * base_rate, 2),
        "roc_auc": round(float(auc), 3),
        "average_precision": round(float(ap), 3),
        "top10_share": 0.10,
        "top10_flagged": int(k),
        "top10_caught": caught,
        "top10_of_all_cancellations_pct": round(100 * caught / cancelled_total, 1),
        "top10_precision_pct": round(100 * caught / k, 1),
        "lift": round(float(lift), 2),
        "top10_revenue_egp": round(revenue_at_risk),
        "top10_revenue_lost_egp": round(revenue_lost_top),
        "test_revenue_egp": round(float(test["revenue"].sum())),
        "mean_adr": round(float(df["adr"].mean()), 2),
        "no_deposit_auc": round(float(auc_clean), 3),
        "no_deposit_ap": round(float(ap_clean), 3),
        "no_deposit_top10_caught": caught_c,
        "no_deposit_top10_precision_pct": round(100 * caught_c / k, 1),
        "non_refund_rows": nr_rows,
        "non_refund_cancel_pct": nr_cancel_pct,
    }
    (ROOT / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    joblib.dump({"model": model, "clean": clean, "columns": X, "clean_columns": X_clean, "cats": CATS}, ROOT / "model.joblib")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
