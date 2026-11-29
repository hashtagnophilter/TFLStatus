import json
import logging
import re
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from azure.core.pipeline.policies import HttpLoggingPolicy

import function_app
from tests.fakes import FakeTableService, env, minutes, tfl_payload, utc

ROOT = Path(__file__).resolve().parents[1]
MONDAY_NOON = utc(2026, 11, 30, 12, 0)


class TestStorageHttpLogging(unittest.TestCase):
    def run_at(self, service, when, statuses=None):
        response = Mock()
        response.json.return_value = tfl_payload(statuses)
        with (
            patch.dict("os.environ", env(), clear=True),
            patch("function_app.requests.get", return_value=response),
            patch("function_app.TableServiceClient.from_connection_string", return_value=service),
        ):
            function_app.run_status_check(when)

    def test_sdk_http_logging_is_suppressed_but_warnings_kept(self):
        http_logger = logging.getLogger("azure.core.pipeline.policies.http_logging_policy")
        self.assertEqual(http_logger.getEffectiveLevel(), logging.WARNING)
        self.assertEqual(logging.getLogger("urllib3").getEffectiveLevel(), logging.WARNING)

        policy = HttpLoggingPolicy()
        request = Mock()
        request.context.options = {}
        request.context.setdefault.return_value = http_logger
        response = Mock()
        response.http_response.status_code = 400
        response.http_response.headers = {}

        with self.assertLogs(level=logging.INFO) as captured:
            policy.on_request(request)
            policy.on_response(request, response)
            http_logger.warning("Storage diagnostic warning")

        self.assertEqual([r.getMessage() for r in captured.records], ["Storage diagnostic warning"])

    def test_routine_runs_log_nothing_and_delay_events_log_once(self):
        service = FakeTableService()
        with self.assertNoLogs(level=logging.INFO):
            self.run_at(service, MONDAY_NOON)
            self.run_at(service, MONDAY_NOON + minutes(2))

        with self.assertLogs(level=logging.INFO) as captured:
            self.run_at(service, MONDAY_NOON + minutes(4), {"metropolitan": "Minor Delays"})
            self.run_at(service, MONDAY_NOON + minutes(6))

        self.assertEqual(captured.output, [
            "INFO:root:metropolitan: delay started: Minor Delays - metropolitan: Minor Delays",
            "INFO:root:metropolitan: delay ended after 2 min (Good Service)",
        ])

    def test_storage_write_error_is_logged_and_run_fails(self):
        service = FakeTableService()
        service.failing.add("TFLState")

        with self.assertLogs(level=logging.ERROR) as captured, self.assertRaises(RuntimeError):
            self.run_at(service, MONDAY_NOON)

        self.assertIn("ERROR:root:metropolitan: TFLState unavailable", captured.output)

    def test_host_json_keeps_user_logs_for_every_function(self):
        log_levels = json.loads((ROOT / "host.json").read_text())["logging"]["logLevel"]
        functions = re.findall(r"^def (\w+)\(timer", (ROOT / "function_app.py").read_text(), re.M)

        self.assertEqual(sorted(functions), ["TfLStatusMonitor", "TfLStatusMonitorLate"])
        for name in functions:
            self.assertEqual(log_levels.get(f"Function.{name}.User"), "Information")


if __name__ == "__main__":
    unittest.main()
