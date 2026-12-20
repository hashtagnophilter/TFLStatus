import unittest

from analysis.storyboard_severity import LINES, build_views


class StoryboardSeverityTest(unittest.TestCase):
    def setUp(self):
        self.shares = []
        for line, eligible, counts in zip(LINES, (10, 20, 70), ((5, 3, 1), (2, 1, 0), (7, 4, 2))):
            for tier, count in zip(("any", "severe", "no_service"), counts):
                self.shares.append({
                    "line": line, "tier": tier, "disrupted_slots": str(count),
                    "eligible_slots": str(eligible), "day_low": "0.1", "day_high": "0.3",
                    "week_low": "0.05", "week_high": "0.4",
                })

    def test_pooled_counts_are_weighted_and_ranges_are_not_averaged(self):
        rows = build_views(self.shares, "2026-02-10", "2026-12-16")
        self.assertEqual(len(rows), 12)
        pooled = next(row for row in rows if row["view"] == "all_three_lines" and row["severity"] == "any")
        self.assertEqual((pooled["disrupted_checks"], pooled["eligible_checks"]), (14, 100))
        self.assertEqual(pooled["share_percent"], 14)
        self.assertEqual(pooled["day_low_percent"], "")
        met = next(row for row in rows if row["view"] == "metropolitan" and row["severity"] == "any")
        self.assertEqual(met["share_percent"], 50)
        self.assertEqual(met["day_low_percent"], 10)
        self.assertEqual(met["week_high_percent"], 40)

    def test_missing_duplicate_or_inconsistent_tier_is_rejected(self):
        with self.assertRaises(ValueError):
            build_views(self.shares[:-1], "start", "end")
        with self.assertRaises(ValueError):
            build_views(self.shares + [self.shares[0]], "start", "end")
        inconsistent = [row.copy() for row in self.shares]
        inconsistent[1]["disrupted_slots"] = "6"
        with self.assertRaises(ValueError):
            build_views(inconsistent, "start", "end")


if __name__ == "__main__":
    unittest.main()
