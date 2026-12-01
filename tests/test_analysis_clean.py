import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from analysis.clean import SLOTS_PER_DAY, apply_policy, clean
from analysis.cp3_cleaning_check import write_outputs
from analysis.incidents import annotate
from analysis.load import LINES
from analysis.quality import slot_rule_comparison

MONDAY = datetime(2026, 3, 2, 5, tzinfo=timezone.utc)  # 05:00 London (GMT)
MET_DROPPED = {0, 100, 101, 102, 103, 200, 201, 202, 203, 204, 300, 301, 400}


def row(line, ts, status, reason=""):
    return {"PartitionKey": line, "RowKey": f"status_{int(ts.timestamp())}",
            "timestamp": ts.replace(tzinfo=None).isoformat(), "previous_status": status,
            "reason": reason, "severity": 10}


def met_status(i):
    if 302 <= i <= 310:
        return "Minor Delays", "Minor delays"
    if 395 <= i <= 405:
        return "Minor Delays", "reason A" if i < 400 else "reason B"
    return "Good Service", ""


def fixture():
    """Monday 2 March is the only complete day; Tuesday 05:00 is a partial day."""
    rows = []
    for line in LINES:
        rows.append(row(line, MONDAY - timedelta(minutes=2), "Good Service"))  # overnight
        rows.append(row(line, MONDAY + timedelta(days=1), "Good Service"))  # partial next day
        for i in range(SLOTS_PER_DAY):
            if (line == "metropolitan" and i in MET_DROPPED) or 200 <= i <= 204:
                continue
            status, reason = met_status(i) if line == "metropolitan" else ("Good Service", "")
            ts = MONDAY + timedelta(minutes=2 * i)
            if line == "metropolitan" and i == 50:
                ts -= timedelta(milliseconds=100)  # arrives just before its slot
            rows.append(row(line, ts, status, reason))
    rows.append(row("metropolitan", MONDAY + timedelta(minutes=120, seconds=30), "Severe Delays"))  # slot 60
    return rows


class CleanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = clean(fixture())
        slots = cls.result["slots"]
        cls.met = slots[slots["line"] == "metropolitan"].set_index("slot_index")
        gaps = cls.result["gaps"]
        cls.gaps = gaps[gaps["line"] == "metropolitan"].set_index("first_slot_index")

    def test_window_excludes_partial_days_and_every_row_is_accounted_for(self):
        window = self.result["window"]
        self.assertEqual(window["last"], date(2026, 3, 2))
        self.assertEqual(set(window["first"].values()), {date(2026, 3, 2)})
        for line, ledger in self.result["ledger"].items():
            self.assertTrue(ledger["accountedFor"], line)
            self.assertEqual(ledger["overnight 01:00-05:00"], 1)
            self.assertEqual(ledger["after last complete day"], 1)
        with self.assertRaises(ValueError):
            clean(fixture(), until=date(2026, 3, 3))

    def test_early_poll_is_filed_in_its_own_slot_and_latest_poll_wins(self):
        self.assertTrue(self.met.loc[50, "observed"])
        self.assertEqual(self.result["ledger"]["metropolitan"]["duplicate in two-minute slot"], 1)
        self.assertEqual(self.met.loc[60, "status"], "Severe Delays")
        floor = clean(fixture(), slot_rule="floor")
        self.assertEqual(floor["ledger"]["metropolitan"]["duplicate in two-minute slot"], 2)

    def test_quality_report_compares_slot_filing_in_same_window(self):
        comparison = slot_rule_comparison(fixture(), self.result).set_index("line")
        self.assertEqual(comparison.loc["metropolitan", "nearest_duplicates"], 1)
        self.assertEqual(comparison.loc["metropolitan", "floor_duplicates"], 2)
        self.assertEqual(comparison.loc["metropolitan", "nearest_observed"],
                         comparison.loc["metropolitan", "floor_observed"] + 1)

    def test_gap_decisions(self):
        self.assertEqual(self.gaps.loc[0, "decision"], "missing_day_edge")
        self.assertEqual(self.gaps.loc[100, "decision"], "filled")
        self.assertEqual(self.gaps.loc[200, "decision"], "missing_long")
        self.assertEqual(self.gaps.loc[300, "decision"], "missing_short_disagree")
        self.assertEqual(self.gaps.loc[100, "scope"], "this line only")
        self.assertEqual(self.gaps.loc[200, "scope"], "all lines missing")
        self.assertEqual(list(self.met.loc[100:103, "status"]), ["Good Service"] * 4)
        self.assertTrue(self.met.loc[200:204, "status"].isna().all())
        self.assertTrue(self.met.loc[300:301, "status"].isna().all())

    def test_filled_gap_keeps_reason_only_when_unchanged(self):
        self.assertEqual(self.met.loc[400, "status"], "Minor Delays")
        self.assertEqual(self.met.loc[400, "reason_imputation"], "reason_changed")
        self.assertTrue(pd.isna(self.met.loc[400, "reason"]))
        self.assertEqual(self.met.loc[101, "reason_imputation"], "carried")

    def test_sensitivity_policies_fill_disagreeing_gaps(self):
        slots, gaps = self.result["slots"], self.result["gaps"]
        rows = self.met.loc[300:301, "slot"]
        where = slots["line"].eq("metropolitan") & slots["slot"].isin(rows)
        expected = {"primary": [None, None], "locf": ["Good Service"] * 2,
                    "nocb": ["Minor Delays"] * 2, "midpoint": ["Good Service", "Minor Delays"]}
        for policy, values in expected.items():
            got = apply_policy(slots, gaps, policy)[where].tolist()
            self.assertEqual([None if v != v else v for v in got], values, policy)

    def test_analysis_export_keeps_enriched_poll_flags(self):
        enriched = annotate(self.result["slots"])
        with tempfile.TemporaryDirectory() as directory:
            write_outputs({**self.result, "slots": enriched}, Path(directory),
                          extra_slot_columns=("slot_index", "core", "excluded"))
            saved = pd.read_csv(Path(directory) / "poll_slots.csv.gz")
        selected = saved[(saved["line"] == "metropolitan") & (saved["slot_index"] == 60)].iloc[0]
        self.assertEqual(selected["status"], "Severe Delays")
        self.assertTrue(selected["core"])
        self.assertFalse(selected["excluded"])


if __name__ == "__main__":
    unittest.main()
