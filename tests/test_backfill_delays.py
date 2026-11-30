import unittest
from datetime import datetime, timedelta

import backfill_delays as bf
from function_app import NOT_OBSERVED

T0 = datetime(2026, 11, 2, 8, 0)
RUN_TIME = datetime(2026, 11, 28, 12, 0)


def polls(*statuses, start=T0, step=2):
    """One poll per status every `step` minutes; None leaves a missed poll."""
    return [(start + timedelta(minutes=i * step), s, f"reason {s}") for i, s in enumerate(statuses) if s]


def row(start, **fields):
    return {"PartitionKey": start.strftime("%Y-%m-%d"), "RowKey": f"metropolitan_{bf._epoch(start)}",
            "start_time": start.isoformat(), "severity": "Minor Delays", **fields}


def apply(rows, actions):
    by_key = {(r["PartitionKey"], r["RowKey"]): dict(r) for r in rows}
    for a in actions:
        key = (a["entity"]["PartitionKey"], a["entity"]["RowKey"])
        by_key.setdefault(key, {}).update(a["entity"])
    return list(by_key.values())


class TestBuildSegments(unittest.TestCase):
    def test_delay_ends_at_first_poll_with_a_different_status(self):
        for next_status in ("Good Service", "Severe Delays", "Service Closed"):
            with self.subTest(next_status=next_status):
                segs = bf.build_segments(polls("Good Service", "Minor Delays", "Minor Delays", next_status), RUN_TIME)

                minor = segs[1]
                self.assertEqual((minor["start"], minor["end"]), (T0 + timedelta(minutes=2), T0 + timedelta(minutes=6)))
                self.assertEqual((minor["ended_by"], minor["end_estimated"]), (next_status, False))

    def test_polling_gap_ends_delay_two_minutes_after_last_poll(self):
        data = polls("Minor Delays", "Minor Delays") + polls("Minor Delays", start=T0 + timedelta(minutes=40))

        first, second = bf.build_segments(data, RUN_TIME)
        self.assertEqual(first["end"], T0 + timedelta(minutes=4))
        self.assertEqual((first["ended_by"], first["end_estimated"]), (NOT_OBSERVED, True))
        self.assertEqual(second["start"], T0 + timedelta(minutes=40))

    def test_final_segment_stays_open_only_while_polling_is_current(self):
        data = polls("Minor Delays", "Minor Delays")
        self.assertIsNone(bf.build_segments(data, T0 + timedelta(minutes=5))[-1]["end"])
        self.assertEqual(bf.build_segments(data, RUN_TIME)[-1]["end_estimated"], True)


class TestPlanLineActions(unittest.TestCase):
    def test_fills_open_rows_inserts_missed_periods_and_is_idempotent(self):
        history = polls("Good Service", "Minor Delays", "Minor Delays", "Suspended", "Suspended", "Good Service")
        rows = [row(T0 + timedelta(minutes=2))]

        actions, stats = bf.plan_line_actions("metropolitan", history, rows, RUN_TIME)

        self.assertEqual((stats["fill_end"], stats["insert_missed"]), (1, 1))
        fill = next(a["entity"] for a in actions if a["action"] == "fill_end")
        self.assertEqual((fill["duration_minutes"], fill["ended_by"], fill["source"]), (4, "Suspended", "backfill"))
        insert = next(a["entity"] for a in actions if a["action"] == "insert_missed")
        self.assertEqual(insert["RowKey"], f"metropolitan_{bf._epoch(T0 + timedelta(minutes=6))}")
        self.assertEqual((insert["severity"], insert["reason"], insert["ended_by"]),
                         ("Suspended", "reason Suspended", "Good Service"))

        self.assertEqual(bf.plan_line_actions("metropolitan", history, apply(rows, actions), RUN_TIME)[0], [])

    def test_recorded_single_poll_duration_is_rounded(self):
        start = T0 + timedelta(minutes=2)
        history = polls("Good Service", "Minor Delays", "Good Service")
        rows = [row(start, end_time=(start + timedelta(seconds=119.99)).isoformat(), duration_minutes=1)]
        history[2] = (start + timedelta(seconds=119.99), "Good Service", "")

        [action], _ = bf.plan_line_actions("metropolitan", history, rows, RUN_TIME)

        self.assertEqual(action["action"], "fix_rounding")
        self.assertEqual((action["entity"]["duration_minutes"], action["entity"]["ended_by"]), (2, "Good Service"))


class TestHammersmithCityGaps(unittest.TestCase):
    def times(self, minutes_list, base=T0):
        return [base + timedelta(minutes=m) for m in minutes_list]

    def test_gap_counts_only_when_reference_lines_kept_polling(self):
        hc = self.times([0, 2, 60, 62])
        reference = self.times(range(0, 64, 2))

        self.assertEqual(bf.find_hc_gaps(hc, [reference, reference]), [(hc[1], hc[2])])
        self.assertEqual(bf.find_hc_gaps(hc, [reference, self.times([0, 2, 60, 62])]), [])

    def test_gaps_after_the_table_name_fix_are_ignored(self):
        base = bf.HC_BUG_FIXED + timedelta(days=1)
        hc = self.times([0, 60], base)
        self.assertEqual(bf.find_hc_gaps(hc, [self.times(range(0, 62, 2), base)]), [])

    def test_gap_row_covers_the_gap_and_is_flagged(self):
        hc_polls = polls("Good Service") + polls("Good Service", start=T0 + timedelta(minutes=60))
        gap = (T0, T0 + timedelta(minutes=60))

        [action], stats = bf.plan_line_actions("hammersmith-city", hc_polls, [], RUN_TIME, [gap])

        entity = action["entity"]
        self.assertEqual(action["action"], "insert_hc_gap")
        self.assertEqual((entity["severity"], entity["duration_minutes"], entity["ended_by"]),
                         (bf.HC_GAP_SEVERITY, 58, "Good Service"))
        self.assertTrue(entity["start_estimated"])
        self.assertEqual(stats["unmatched_existing_rows"], 0)


if __name__ == "__main__":
    unittest.main()
