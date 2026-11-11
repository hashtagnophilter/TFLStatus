import io
import logging
import os
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from azure.core.pipeline import PipelineContext, PipelineRequest, PipelineResponse
from azure.core.pipeline.policies import HttpLoggingPolicy
from azure.core.rest import HttpRequest
from azure.core.credentials import AzureNamedKeyCredential
from azure.data.tables import TableServiceClient

import function_app


class TestMonitorLogging(unittest.TestCase):
    def test_sdk_http_logging_suppresses_info_but_keeps_warnings(self):
        logger = logging.getLogger("azure.core.pipeline.policies.http_logging_policy")
        root = logging.getLogger()
        original_root_level = root.level
        root.setLevel(logging.INFO)
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        logger.addHandler(handler)
        try:
            request = PipelineRequest(
                HttpRequest("GET", "https://example.table.core.windows.net/example"),
                PipelineContext(None),
            )
            policy = HttpLoggingPolicy()
            policy.on_request(request)
            response = MagicMock(status_code=200, headers={})
            policy.on_response(request, PipelineResponse(request.http_request, response, request.context))
            logger.warning("storage warning")
        finally:
            logger.removeHandler(handler)
            handler.close()
            root.setLevel(original_root_level)

        self.assertNotIn("Request URL", stream.getvalue())
        self.assertNotIn("Response status", stream.getvalue())
        self.assertIn("storage warning", stream.getvalue())

    def test_monitors_write_state_and_delays_without_logging_api_payload(self):
        monitors = (
            (function_app.TFLMonitor, "metropolitan", "MetropolitanLineDelays"),
            (function_app.BakerlooMonitor, "bakerloo", "BakLineDelays"),
            (function_app.HammersmithCityMonitor, "hammersmith-city", "HCDelays"),
            (function_app.CircleMonitor, "circle", "CircleDelays"),
        )
        response = MagicMock()
        response.json.return_value = [{
            "lineStatuses": [{
                "statusSeverityDescription": "Minor Delays",
                "statusSeverity": 9,
                "reason": "signal issue",
                "affectedStops": [],
            }],
            "unnecessary_payload": "payload-must-not-be-logged",
        }]
        validator = TableServiceClient(
            endpoint="https://example.table.core.windows.net",
            credential=AzureNamedKeyCredential("example", "Zm9v"),
        )

        for monitor, line, delay_table in monitors:
            with self.subTest(line=line):
                state_client = MagicMock()
                state_client.query_entities.return_value = [{
                    "previous_status": "Good Service",
                    "timestamp": "2026-11-11T09:00:00",
                    "RowKey": "status_1",
                }]
                delay_client = MagicMock()
                service = MagicMock()

                def get_table_client(name):
                    validator.get_table_client(name)
                    return state_client if name == "TFLState" else delay_client

                service.get_table_client.side_effect = get_table_client
                timer = MagicMock(past_due=False)
                with patch.dict(os.environ, {"STORAGE_CONNECTION_STRING": "x" * 60}), \
                     patch("function_app.datetime") as clock, \
                     patch("function_app.requests.get", return_value=response), \
                     patch("function_app.TableServiceClient.from_connection_string", return_value=service), \
                     self.assertLogs(level="INFO") as logs:
                    clock.now.return_value = datetime(2026, 11, 11, 9, 2)
                    clock.fromisoformat.side_effect = datetime.fromisoformat
                    monitor(timer)

                service.get_table_client.assert_any_call(delay_table)
                delay = delay_client.upsert_entity.call_args.args[0]
                state = state_client.upsert_entity.call_args.args[0]
                self.assertEqual(delay["severity"], "Minor Delays")
                self.assertEqual(delay["reason"], "signal issue")
                self.assertEqual(state["PartitionKey"], line)
                self.assertEqual(state["previous_status"], "Minor Delays")
                self.assertNotIn("payload-must-not-be-logged", "\n".join(logs.output))
                self.assertTrue(any("RECORDED NEW DELAY" in message for message in logs.output))


if __name__ == "__main__":
    unittest.main()
