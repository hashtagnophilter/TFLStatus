import logging
import unittest
from unittest.mock import Mock, patch

import function_app
from tests.fakes import FakeTableService, env, minutes, naive, tfl_payload, utc

MONDAY_NOON = utc(2026, 11, 30, 12, 0)


class TestCollectionWindow(unittest.TestCase):
    def test_gmt_window_edges(self):
        cases = {
            utc(2026, 11, 30, 4, 59): False,  # Mon 04:59 London
            utc(2026, 11, 30, 5, 0): True,  # Mon 05:00
            utc(2026, 11, 30, 0, 30): False,  # Sunday night tail
            utc(2026, 12, 4, 23, 58): True,  # Fri 23:58
            utc(2026, 12, 5, 0, 30): True,  # Fri night tail, Sat 00:30
            utc(2026, 12, 5, 1, 0): False,  # Sat 01:00
            utc(2026, 12, 6, 12, 0): False,  # Sunday
        }
        for when, expected in cases.items():
            with self.subTest(when=when):
                self.assertEqual(function_app.in_collection_window(when), expected)

    def test_bst_window_edges(self):
        cases = {
            utc(2026, 6, 1, 3, 59): False,  # Mon 04:59 BST
            utc(2026, 6, 1, 4, 0): True,  # Mon 05:00 BST
            utc(2026, 6, 1, 23, 30): True,  # Tue 00:30 BST
            utc(2026, 6, 2, 0, 0): False,  # Tue 01:00 BST
            utc(2026, 6, 5, 23, 58): True,  # Sat 00:58 BST
            utc(2026, 6, 6, 0, 0): False,  # Sat 01:00 BST
        }
        for when, expected in cases.items():
            with self.subTest(when=when):
                self.assertEqual(function_app.in_collection_window(when), expected)


class StatusMonitorTestCase(unittest.TestCase):
    def setUp(self):
        self.service = FakeTableService()

    def run_at(self, when, statuses=None):
        response = Mock()
        response.json.return_value = tfl_payload(statuses)
        with (
            patch.dict("os.environ", env(), clear=True),
            patch("function_app.requests.get", return_value=response) as get,
            patch("function_app.TableServiceClient.from_connection_string", return_value=self.service),
        ):
            function_app.run_status_check(when)
        return get

    def delay_rows(self, table="MetLineDelays"):
        return sorted(self.service.rows(table), key=lambda r: r["start_time"])

    def pointer(self, line="metropolitan"):
        return self.service.tables["TFLLatest"][("latest", line)]


class TestStatusMonitor(StatusMonitorTestCase):
    def test_outside_window_makes_no_calls(self):
        get = self.run_at(utc(2026, 12, 5, 12, 0))
        get.assert_not_called()
        self.assertEqual(self.service.tables, {})

    def test_single_tfl_call_writes_state_and_pointer_for_every_line(self):
        get = self.run_at(MONDAY_NOON)

        get.assert_called_once()
        self.assertIn("metropolitan,bakerloo,hammersmith-city,circle", get.call_args.args[0])
        state = {r["PartitionKey"]: r for r in self.service.rows("TFLState")}
        self.assertEqual(set(state), {"metropolitan", "bakerloo", "hammersmith-city", "circle"})
        self.assertEqual(state["circle"], {
            "PartitionKey": "circle",
            "RowKey": f"status_{int(MONDAY_NOON.timestamp())}",
            "previous_status": "Good Service",
            "timestamp": naive(MONDAY_NOON).isoformat(),
            "severity": 10,
            "reason": "",
        })
        self.assertEqual(self.pointer("circle")["status"], "Good Service")

    def test_uses_pointer_instead_of_scanning_state_history(self):
        self.run_at(MONDAY_NOON)
        state_client = self.service.get_table_client("TFLState")
        self.assertTrue(state_client.queries)
        self.assertTrue(all("RowKey ge 'status_" in q for q in state_client.queries))

        state_client.queries.clear()
        self.run_at(MONDAY_NOON + minutes(2))
        self.assertEqual(state_client.queries, [])

    def test_delay_duration_is_measured_from_start(self):
        self.run_at(MONDAY_NOON)
        start = MONDAY_NOON + minutes(2)
        for i in range(5):
            self.run_at(start + minutes(2 * i), {"metropolitan": "Minor Delays"})
        self.run_at(start + minutes(10))

        [row] = self.delay_rows()
        self.assertEqual(row["RowKey"], f"metropolitan_{int(start.timestamp())}")
        self.assertEqual(row["PartitionKey"], "2026-11-30")
        self.assertEqual(row["start_time"], naive(start).isoformat())
        self.assertEqual(row["end_time"], naive(start + minutes(10)).isoformat())
        self.assertEqual(row["duration_minutes"], 10)
        self.assertEqual(row["ended_by"], "Good Service")
        self.assertIs(row["end_estimated"], False)
        self.assertEqual(row["affected_stops"], '["Baker Street"]')
        self.assertNotIn("open_delay_rk", self.pointer())

    def test_severity_change_closes_previous_record_and_opens_new_one(self):
        self.run_at(MONDAY_NOON, {"metropolitan": "Minor Delays"})
        self.run_at(MONDAY_NOON + minutes(2), {"metropolitan": "Minor Delays"})
        self.run_at(MONDAY_NOON + minutes(4), {"metropolitan": "Severe Delays"})

        minor, severe = self.delay_rows()
        self.assertEqual((minor["severity"], minor["duration_minutes"], minor["ended_by"]),
                         ("Minor Delays", 4, "Severe Delays"))
        self.assertEqual(severe["severity"], "Severe Delays")
        self.assertNotIn("end_time", severe)
        self.assertEqual(self.pointer()["open_delay_rk"], severe["RowKey"])

    def test_hammersmith_city_uses_valid_table_name(self):
        self.run_at(MONDAY_NOON, {"hammersmith-city": "Severe Delays"})

        [row] = self.service.rows("HCDelays")
        self.assertTrue(row["RowKey"].startswith("hammersmith-city_"))

    def test_suspended_and_part_closure_are_tracked_as_delays(self):
        self.run_at(MONDAY_NOON, {"bakerloo": "Suspended", "circle": "Part Closure"})

        self.assertEqual([r["severity"] for r in self.service.rows("BakLineDelays")], ["Suspended"])
        self.assertEqual([r["severity"] for r in self.service.rows("CircleDelays")], ["Part Closure"])

    def test_delay_after_suspended_is_recorded(self):
        self.run_at(MONDAY_NOON, {"metropolitan": "Suspended"})
        self.run_at(MONDAY_NOON + minutes(2), {"metropolitan": "Minor Delays"})

        suspended, minor = self.delay_rows()
        self.assertEqual(suspended["ended_by"], "Minor Delays")
        self.assertEqual(minor["severity"], "Minor Delays")

    def test_service_closed_ends_delay(self):
        self.run_at(MONDAY_NOON, {"metropolitan": "Minor Delays"})
        self.run_at(MONDAY_NOON + minutes(2), {"metropolitan": "Service Closed"})

        [row] = self.delay_rows()
        self.assertEqual((row["ended_by"], row["duration_minutes"]), ("Service Closed", 2))

    def test_polling_break_closes_delay_at_last_poll_and_reopens(self):
        self.run_at(MONDAY_NOON, {"metropolitan": "Minor Delays"})
        self.run_at(MONDAY_NOON + minutes(30), {"metropolitan": "Minor Delays"})

        before, after = self.delay_rows()
        self.assertEqual(before["end_time"], naive(MONDAY_NOON + minutes(2)).isoformat())
        self.assertEqual(before["ended_by"], function_app.NOT_OBSERVED)
        self.assertIs(before["end_estimated"], True)
        self.assertEqual(after["start_time"], naive(MONDAY_NOON + minutes(30)).isoformat())

    def test_one_line_failure_does_not_block_other_lines(self):
        self.service.create_table_if_not_exists("BakLineDelays")
        self.service.failing.add("BakLineDelays")

        with self.assertLogs(level=logging.ERROR) as logs, self.assertRaisesRegex(RuntimeError, "bakerloo"):
            self.run_at(MONDAY_NOON, {"bakerloo": "Minor Delays", "circle": "Minor Delays"})

        self.assertIn("ERROR:root:bakerloo: BakLineDelays unavailable", logs.output)
        self.assertEqual(len(self.service.rows("CircleDelays")), 1)
        self.assertEqual(len(self.service.rows("TFLLatest")), 3)

    def test_tfl_api_error_is_logged_without_storage_calls(self):
        with (
            patch.dict("os.environ", env(), clear=True),
            patch("function_app.requests.get", side_effect=function_app.requests.exceptions.Timeout("slow")),
            self.assertLogs(level=logging.ERROR) as logs,
        ):
            function_app.run_status_check(MONDAY_NOON)

        self.assertEqual(logs.output, ["ERROR:root:TfL API error: slow"])
        self.assertEqual(self.service.tables, {})


class TestPointerBootstrap(StatusMonitorTestCase):
    def seed_history(self, last_poll, open_delay_start):
        self.service.add("TFLState", {
            "PartitionKey": "metropolitan",
            "RowKey": f"status_{int(last_poll.timestamp())}",
            "previous_status": "Minor Delays",
            "timestamp": naive(last_poll).isoformat(),
        })
        self.service.add("MetLineDelays", {
            "PartitionKey": naive(open_delay_start).strftime("%Y-%m-%d"),
            "RowKey": f"metropolitan_{int(open_delay_start.timestamp())}",
            "start_time": naive(open_delay_start).isoformat(),
            "severity": "Minor Delays",
        })

    def test_recent_history_continues_open_delay(self):
        self.seed_history(MONDAY_NOON - minutes(2), MONDAY_NOON - minutes(30))
        self.run_at(MONDAY_NOON)

        [row] = self.delay_rows()
        self.assertEqual((row["duration_minutes"], row["ended_by"]), (30, "Good Service"))

    def test_stale_history_closes_open_delay_as_estimated(self):
        self.seed_history(MONDAY_NOON - minutes(180), MONDAY_NOON - minutes(240))
        self.run_at(MONDAY_NOON, {"metropolitan": "Minor Delays"})

        old, new = self.delay_rows()
        self.assertEqual(old["end_time"], naive(MONDAY_NOON - minutes(178)).isoformat())
        self.assertEqual((old["duration_minutes"], old["end_estimated"]), (62, True))
        self.assertEqual(new["start_time"], naive(MONDAY_NOON).isoformat())


if __name__ == "__main__":
    unittest.main()
