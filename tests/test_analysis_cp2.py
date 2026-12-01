import unittest
from datetime import datetime, timezone

import pandas as pd

from analysis.cp2_reconcile import daily_counts, pair_counts, poll_slots
from dashboard.metrics import HOURS, build_snapshot

NOW = datetime(2026, 4, 4, 12, tzinfo=timezone.utc)  # completed week Mon 30 Mar - Fri 3 Apr (BST)
CUTOFF = datetime(2026, 4, 4, 0, tzinfo=timezone.utc)  # Saturday 01:00 London


def poll(line, ts, status):
    epoch = int(datetime.fromisoformat(ts).replace(tzinfo=timezone.utc).timestamp())
    return {"PartitionKey": line, "RowKey": f"status_{epoch}", "timestamp": ts, "previous_status": status}


ROWS = [
    poll("metropolitan", "2026-03-30T07:00:10", "Good Service"),    # Mon 08:00 BST, first day after clocks change
    poll("metropolitan", "2026-03-30T07:01:50", "Minor Delays"),    # same two-minute slot, later wins
    poll("metropolitan", "2026-03-30T23:30:00", "Severe Delays"),   # Tue 00:30 BST belongs to Monday
    poll("metropolitan", "2026-03-31T00:30:00", "Good Service"),    # Tue 01:30 BST: overnight gap, excluded
    poll("metropolitan", "2026-04-03T23:10:00", "Part Suspended"),  # Sat 00:10 BST belongs to Friday
    poll("metropolitan", "2026-04-04T00:00:00", "Good Service"),    # at cutoff, excluded
    poll("bakerloo", "2026-03-30T07:00:30", "Severe Delays"),
    poll("bakerloo", "2026-03-31T16:00:00", "Reduced Service"),
    poll("circle", "2026-03-30T07:01:00", "Service Closed"),
    poll("hammersmith-city", "2026-03-30T23:31:00", "Minor Delays"),
]


class IndependentRebuildTest(unittest.TestCase):
    def test_matches_dashboard_on_boundary_cases(self):
        snapshot = build_snapshot(ROWS, {}, NOW)
        slots, duplicates = poll_slots(ROWS, CUTOFF)
        rebuilt = daily_counts(slots, pd.Timestamp(snapshot["dataThroughFriday"]).date())
        self.assertEqual(duplicates, 1)
        self.assertEqual(len(rebuilt), len(snapshot["daily"]))
        for row in snapshot["daily"]:
            mine = rebuilt[row["line"], row["date"]]
            for field in ("observed", "good", "disrupted", "closed", "other", "statuses"):
                self.assertEqual(mine[field], row[field], (row["line"], row["date"], field))
            self.assertEqual([[h, *mine["hours"][h]] for h in HOURS],
                             [[h, *cells] for h, _, *cells in row["hours"]])
        monday = rebuilt["metropolitan", "2026-03-30"]
        self.assertEqual(monday["statuses"], {"Minor Delays": 1, "Severe Delays": 1})
        self.assertEqual(monday["hours"][8][0], 1)
        self.assertEqual(rebuilt["metropolitan", "2026-04-03"]["hours"][0][0], 1)

    def test_pairs_match_dashboard(self):
        snapshot = build_snapshot(ROWS, {}, NOW)
        slots, _ = poll_slots(ROWS, CUTOFF)
        expected = {(p["date"], p["a"], p["b"]): {k: p[k] for k in ("overlap", "aDisrupted", "bDisrupted", "both")}
                    for p in snapshot["pairs"]}
        self.assertEqual(pair_counts(slots), expected)
        self.assertEqual(expected[("2026-03-30", "bakerloo", "metropolitan")],
                         {"overlap": 1, "aDisrupted": 1, "bDisrupted": 1, "both": 1})


if __name__ == "__main__":
    unittest.main()
