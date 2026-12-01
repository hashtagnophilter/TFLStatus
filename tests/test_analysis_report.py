import unittest

import pandas as pd

from analysis.report import _commute_row, _daily_row, _points, _verdict_reading


class ReportTest(unittest.TestCase):
    def test_summary_does_not_assert_replication_for_weaker_verdicts(self):
        strong = {"verdict": "replicated", "week_verdict": "replicated"}
        self.assertIn("held in both halves", _verdict_reading(strong))
        strong["week_verdict"] = "no clear difference"
        reading = _verdict_reading(strong)
        self.assertIn("week-block verdict was 'no clear difference'", reading)
        self.assertNotIn("held in both halves", reading)

    def test_gap_effect_keeps_two_decimal_places(self):
        self.assertEqual(_points(0.0011, 2), "+0.11 points")

    def test_commute_row_explains_window_counts_and_minutes(self):
        odds = pd.Series({"band": "am_peak", "days": 2, "windows": 4, "hit_windows": 1,
                          "share": 0.25, "low": 0.1, "high": 0.4, "week_low": 0.05, "week_high": 0.5,
                          "one_in": 4.0})
        duration = pd.Series({"days": 2, "windows": 4, "disrupted_minutes_total": 20, "zero_windows": 3,
                              "mean_minutes": 5.0, "mean_low": 2.0, "mean_high": 8.0,
                              "mean_week_low": 1.0, "mean_week_high": 9.0,
                              "median_minutes": 0.0, "median_low": 0.0, "median_high": 0.0,
                              "median_week_low": 0.0, "median_week_high": 0.0})
        row = _commute_row("Test journey", odds, duration)
        self.assertIn("1/4: 25.0%", row[3])
        self.assertIn("1 in 4.0 windows", row[3])
        self.assertEqual(row[4], "20/4")
        self.assertIn("5.0 (D 2.0 to 8.0", row[5])
        self.assertIn("0.0 (D 0.0 to 0.0", row[6])
        self.assertEqual(row[7], "3/4 (75%)")
        duration["zero_windows"] = 2
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            _commute_row("Test journey", odds, duration)

    def test_daily_row_contains_sum_days_and_zero_count(self):
        item = pd.Series({"days": 2, "daily_share_sum": 0.5, "zero_days": 1,
                          "average": 0.25, "average_low": 0.1, "average_high": 0.4,
                          "average_week_low": 0.0, "average_week_high": 0.5,
                          "median": 0.25, "median_low": 0.1, "median_high": 0.4,
                          "median_week_low": 0.0, "median_week_high": 0.5})
        row = _daily_row(item, "Test line", "days", "average", "median")
        self.assertEqual(row[1:3], ["2", "50.0"])
        self.assertIn("25.0%", row[3])
        self.assertEqual(row[-1], "1/2 (50%)")


if __name__ == "__main__":
    unittest.main()
