import unittest
from datetime import datetime, timezone

from analysis.cp1_export_check import account_state_rows, multi_severity_reasons

CUTOFF = datetime(2026, 11, 28, 1, tzinfo=timezone.utc)


def poll(ts, status="Good Service", reason=""):
    epoch = int(datetime.fromisoformat(ts).replace(tzinfo=timezone.utc).timestamp())
    return {"RowKey": f"status_{epoch}", "timestamp": ts, "previous_status": status, "reason": reason}


class AccountStateRowsTest(unittest.TestCase):
    def test_every_row_gets_exactly_one_outcome(self):
        rows = [
            {"RowKey": "current", "timestamp": "2026-11-23T09:00:00", "previous_status": "Good Service"},
            poll("2026-11-23T09:00:00"),                    # Monday 09:00 London: kept
            poll("2026-11-23T09:00:30", "Minor Delays"),    # same two-minute slot: duplicate, later wins
            poll("2026-11-22T09:00:00"),                    # Sunday: outside window
            poll("2026-11-24T02:30:00"),                    # 02:30 London: outside window
            poll("2026-11-28T01:00:00"),                    # exactly at cutoff
            {"RowKey": "status_1", "timestamp": "2026-11-23T09:10:00", "previous_status": ""},
        ]
        outcomes, slots = account_state_rows(rows, CUTOFF)
        self.assertEqual(sum(outcomes.values()), len(rows))
        self.assertEqual(outcomes["not a poll row"], 1)
        self.assertEqual(outcomes["kept"], 1)
        self.assertEqual(outcomes["duplicate in two-minute slot"], 1)
        self.assertEqual(outcomes["outside weekday 05:00-01:00 window"], 2)
        self.assertEqual(outcomes["at or after cutoff"], 1)
        self.assertEqual(outcomes["missing status"], 1)
        self.assertEqual([status for _, status in slots.values()], ["Minor Delays"])


class MultiSeverityReasonsTest(unittest.TestCase):
    def test_part_suspended_is_not_read_as_full_suspension(self):
        counts, _ = multi_severity_reasons([poll(
            "2026-11-23T09:00:00", "Part Suspended",
            "No service between A and B. Part suspended. GOOD SERVICE on the rest of the line.")])
        self.assertEqual(counts.get("namesAnotherSeverity", 0), 0)

    def test_minor_status_with_severe_clause_is_flagged(self):
        counts, detail = multi_severity_reasons([poll(
            "2026-11-23T09:00:00", "Minor Delays",
            "Minor delays between A and B and SEVERE DELAYS between C and D.")])
        self.assertEqual(counts["namesAnotherSeverity"], 1)
        self.assertEqual(detail[0]["pair"], "Minor Delays -> severe delays")


if __name__ == "__main__":
    unittest.main()
