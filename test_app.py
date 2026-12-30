import json
import unittest

import pandas as pd

import app


class BookingDesk(unittest.TestCase):
    def test_row_from_defaults(self):
        frame = app.row_from({})
        self.assertEqual(len(frame), 1)
        self.assertEqual(frame.iloc[0]["total_nights"], 3)
        self.assertEqual(frame.iloc[0]["total_guests"], 2)
        self.assertEqual(frame.iloc[0]["arrival_month_num"], 7)

    def test_row_from_month_and_guests(self):
        frame = app.row_from({"month": "December", "weekend_nights": 2, "week_nights": 3,
                              "adults": 2, "children": 1, "babies": 1})
        self.assertEqual(frame.iloc[0]["arrival_month_num"], 12)
        self.assertEqual(frame.iloc[0]["total_nights"], 5)
        self.assertEqual(frame.iloc[0]["total_guests"], 4)

    def test_non_refund_scores_higher_than_no_deposit(self):
        a = app.probability(app.row_from({"deposit_type": "Non Refund"}))
        b = app.probability(app.row_from({"deposit_type": "No Deposit"}))
        self.assertGreater(a, b)
        self.assertGreater(a, 0.8)

    def test_long_lead_time_raises_risk(self):
        short = app.probability(app.row_from({"lead_time": 1}))
        long = app.probability(app.row_from({"lead_time": 300}))
        self.assertGreater(long, short)

    def test_repeat_guest_is_safer(self):
        first = app.probability(app.row_from({"repeated": False}))
        repeat = app.probability(app.row_from({"repeated": True}))
        self.assertLess(repeat, first)

    def test_drivers_are_bounded_and_labelled(self):
        frame = app.row_from({"lead_time": 200, "special_requests": 0})
        base = app.probability(frame)
        out = app.drivers(frame, base)
        self.assertLessEqual(len(out), 3)
        for d in out:
            self.assertIn(d["key"], app.LABELS)
            self.assertGreater(abs(d["delta"]), 0.2)

    def test_results_file_matches_model_claims(self):
        r = app.RESULTS
        self.assertEqual(r["rows"], 119390)
        self.assertGreater(r["roc_auc"], 0.8)
        self.assertLessEqual(r["top10_precision_pct"], 100.0)
        self.assertGreater(r["no_deposit_auc"], 0.8)


if __name__ == "__main__":
    unittest.main()
