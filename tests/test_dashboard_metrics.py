import unittest
from datetime import datetime, timezone

from dashboard.metrics import (
    build_snapshot, completed_week, parse_utc, service_date, validate_snapshot,
)

NOW = parse_utc("2026-11-30T15:00:00Z")


def poll(timestamp, status="Good Service", line="metropolitan"):
    return {
        "PartitionKey": line, "RowKey": f"status_{int(parse_utc(timestamp).timestamp())}",
        "timestamp": timestamp, "previous_status": status,
    }


def delay(start, end, status="Minor Delays", **extra):
    return {
        "PartitionKey": start[:10], "RowKey": f"period_{start}",
        "start_time": start, "end_time": end, "severity": status,
        "reason": "Signal failure", "ended_by": "Good Service", **extra,
    }


class ServiceWeekTests(unittest.TestCase):
    def test_completed_week_waits_for_friday_service_tail_in_gmt_and_bst(self):
        for before, after, week, cutoff in [
            ("2026-11-28T00:59:59Z", "2026-11-28T01:00:00Z", "2026-11-23", "2026-11-28T01:00:00Z"),
            ("2026-07-04T00:00:00Z", "2026-07-04T00:00:01Z", "2026-06-29", "2026-07-04T00:00:00Z"),
        ]:
            with self.subTest(week=week):
                monday, end = completed_week(parse_utc(after))
                self.assertEqual(monday.isoformat(), week)
                self.assertEqual(end, parse_utc(cutoff))
                if "11-" in before:
                    self.assertLess(completed_week(parse_utc(before))[0], monday)
        self.assertEqual(completed_week(parse_utc("2026-07-03T23:59:59Z"))[0].isoformat(), "2026-06-22")

    def test_service_dates_use_london_and_assign_after_midnight_to_friday(self):
        self.assertEqual(str(service_date("2026-11-28T00:58:00")), "2026-11-27")
        self.assertEqual(str(service_date("2026-07-03T23:58:00Z")), "2026-07-03")
        self.assertEqual(str(service_date("2026-07-03T04:00:00Z")), "2026-07-03")
        for timestamp in ("2026-11-28T01:00:00Z", "2026-11-30T00:30:00Z",
                          "2026-11-29T05:00:00Z", "2026-07-03T03:59:59Z"):
            self.assertIsNone(service_date(timestamp), timestamp)

    def test_year_boundary_keeps_week_monday_and_excludes_partial_week(self):
        snapshot = build_snapshot([
            poll("2026-12-28T05:00:00Z"), poll("2027-01-01T23:58:00Z"),
            poll("2027-01-02T00:58:00Z"), poll("2027-01-04T05:00:00Z"),
        ], {}, parse_utc("2027-01-04T12:00:00Z"))
        self.assertEqual(snapshot["weeks"], ["2026-12-28"])
        self.assertEqual(snapshot["dataThroughFriday"], "2027-01-01")
        self.assertEqual(sum(r["observed"] for r in snapshot["daily"]), 3)


class SnapshotTests(unittest.TestCase):
    def test_counts_deduplicate_and_separate_missing_closed_other_and_planned(self):
        rows = [
            poll("2026-11-23T05:00:00Z", "Minor Delays"),
            poll("2026-11-23T05:00:01Z"),
            poll("2026-11-23T05:02:00Z", "Service Closed"),
            poll("2026-11-23T05:04:00Z", "Planned Closure"),
            poll("2026-11-23T05:06:00Z", "Special Service"),
            poll("2026-11-23T04:58:00Z", "Severe Delays"),
            poll("2026-11-30T05:00:00Z", "Severe Delays"),
        ]
        snapshot = build_snapshot(rows, {}, NOW)
        monday = next(r for r in snapshot["daily"] if r["line"] == "metropolitan" and r["date"] == "2026-11-23")
        self.assertEqual([monday[k] for k in ("observed", "good", "disrupted", "closed", "other")], [4, 1, 1, 1, 1])
        self.assertEqual(monday["hours"][0], [5, 30, 4, 1, 1, 1, 1])
        self.assertEqual(monday["expected"] - monday["observed"], 596)
        self.assertEqual(snapshot, build_snapshot(reversed(rows), {}, NOW))

    def test_bst_heatmap_uses_local_hour_and_first_dates_do_not_fabricate_history(self):
        snapshot = build_snapshot([
            poll("2026-06-29T06:00:00Z", "Severe Delays"),
            poll("2026-07-01T06:00:00Z", line="bakerloo"),
        ], {}, parse_utc("2026-07-06T15:00:00Z"))
        met = next(r for r in snapshot["daily"] if r["line"] == "metropolitan" and r["date"] == "2026-06-29")
        self.assertEqual(met["hours"][2], [7, 30, 1, 0, 1, 0, 0])
        self.assertFalse(any(r["line"] == "bakerloo" and r["date"] < "2026-07-01" for r in snapshot["daily"]))
        empty = next(r for r in snapshot["daily"] if r["line"] == "metropolitan" and r["date"] == "2026-06-30")
        self.assertEqual(empty["observed"], 0)
        self.assertEqual(empty["good"], 0)

    def test_pairwise_comparison_uses_real_slots_and_only_overlap_denominators(self):
        snapshot = build_snapshot([
            poll("2026-11-23T05:00:00Z", "Minor Delays"),
            poll("2026-11-23T05:02:00Z"),
            poll("2026-11-23T05:04:00Z", "Severe Delays"),
            poll("2026-11-23T05:06:00Z", "Service Closed"),
            poll("2026-11-23T05:00:01Z", "Severe Delays", "bakerloo"),
            poll("2026-11-23T05:02:01Z", "Severe Delays", "bakerloo"),
            poll("2026-11-23T05:06:01Z", "Severe Delays", "bakerloo"),
            poll("2026-11-23T05:08:00Z", "Severe Delays", "bakerloo"),
        ], {}, NOW)
        pair = snapshot["pairs"][0]
        self.assertEqual(pair["overlap"], 2)
        self.assertEqual(pair["both"], 1)
        self.assertEqual(pair["aDisrupted"], 2)  # alphabetical a is Bakerloo
        self.assertEqual(pair["bDisrupted"], 1)

    def test_periods_split_at_service_breaks_and_never_leak_later_endings(self):
        snapshot = build_snapshot([
            poll("2026-11-26T23:00:00Z", "Minor Delays"),
            poll("2026-11-27T05:00:00Z", "Minor Delays"),
            poll("2026-11-28T00:56:00Z", "Minor Delays"),
            poll("2026-11-28T00:58:00Z", "Minor Delays"),
        ], {"metropolitan": [
            delay("2026-11-26T23:00:00Z", "2026-11-27T05:20:00Z"),
            delay("2026-11-28T00:56:00Z", "2026-11-30T05:00:00Z"),
        ]}, NOW)
        periods = snapshot["periods"]
        self.assertEqual([p["durationMinutes"] for p in periods], [120, 20, 4])
        self.assertTrue(periods[0]["clippedEnd"])
        self.assertTrue(periods[1]["clippedStart"])
        self.assertEqual(periods[0]["id"], periods[1]["id"])
        self.assertEqual(periods[2]["date"], "2026-11-27")
        self.assertEqual(periods[2]["end"], "2026-11-28T01:00:00Z")
        self.assertNotEqual(periods[2]["endedBy"], "Good Service")
        self.assertTrue(periods[2]["endEstimated"])

    def test_open_period_stops_at_last_observation_not_at_end_of_week(self):
        snapshot = build_snapshot([
            poll("2026-11-23T07:00:00Z", "Minor Delays"),
            poll("2026-11-23T07:02:00Z", "Minor Delays"),
            poll("2026-11-23T08:00:00Z", "Minor Delays"),
        ], {"metropolitan": [delay("2026-11-23T07:00:00Z", None)]}, NOW)
        self.assertEqual(snapshot["periods"][0]["durationMinutes"], 4)
        self.assertEqual(snapshot["periods"][0]["endedBy"], "not observed")
        self.assertTrue(snapshot["periods"][0]["endEstimated"])
        self.assertFalse(snapshot["periods"][0]["clippedEnd"])

    def test_status_recorded_exactly_at_cutoff_is_not_used_as_observed_ending(self):
        snapshot = build_snapshot([
            poll("2026-11-28T00:58:00Z", "Minor Delays"),
            poll("2026-11-28T01:00:00Z"),
        ], {"metropolitan": [delay("2026-11-28T00:58:00Z", "2026-11-28T01:00:00Z")]}, NOW)
        period = snapshot["periods"][0]
        self.assertNotEqual(period["endedBy"], "Good Service")
        self.assertTrue(period["endEstimated"])
        self.assertTrue(period["clippedEnd"])

    def test_hc_unknown_intervals_do_not_become_observed_status_or_double_count(self):
        unknown = "Unknown delay (not recorded)"
        snapshot = build_snapshot([
            poll("2026-11-23T05:00:00Z", line="hammersmith-city"),
            poll("2026-11-23T05:20:00Z", line="hammersmith-city"),
        ], {"hammersmith-city": [
            delay("2026-11-23T05:02:00Z", "2026-11-23T05:20:00Z", unknown,
                  start_estimated=True, source="backfill-hc-gap"),
            delay("2026-11-23T05:10:00Z", "2026-11-23T05:16:00Z", unknown),
        ]}, NOW)
        row = next(r for r in snapshot["daily"] if r["line"] == "hammersmith-city" and r["date"] == "2026-11-23")
        self.assertEqual(row["knownUnknownMinutes"], 18)
        self.assertEqual(row["observed"], 2)
        self.assertEqual(row["disrupted"], 0)
        self.assertTrue(snapshot["periods"][0]["unknown"])

    def test_validator_rejects_non_reconciling_counts(self):
        snapshot = build_snapshot([poll("2026-11-23T05:00:00Z")], {}, NOW)
        snapshot["daily"][0]["good"] += 1
        with self.assertRaisesRegex(ValueError, "counts do not reconcile"):
            validate_snapshot(snapshot)

    def test_no_source_observations_cannot_generate_successful_report(self):
        with self.assertRaisesRegex(ValueError, "No observations"):
            build_snapshot([], {}, datetime.now(timezone.utc))


if __name__ == "__main__":
    unittest.main()
