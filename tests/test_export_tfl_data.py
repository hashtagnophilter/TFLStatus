import json
import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

from export_tfl_data import export_dataset, get_connection_string, table_names


class TestTfLDataExport(unittest.TestCase):
    @patch.dict(os.environ, {"STORAGE_CONNECTION_STRING": "UseDevelopmentStorage=true"}, clear=True)
    def test_connection_string_rejects_development_alias_without_account_details(self):
        with self.assertRaises(ValueError):
            get_connection_string()

    def test_table_names_include_complete_production_set(self):
        names = table_names("CustomMetropolitan")

        self.assertEqual(names["TFLState"], "TFLState")
        self.assertEqual(names["metropolitan"], "CustomMetropolitan")
        self.assertEqual(names["bakerloo"], "BakLineDelays")
        self.assertEqual(names["hammersmith-city"], "HCDelays")
        self.assertEqual(names["circle"], "CircleDelays")

    @patch("export_tfl_data.TableServiceClient")
    def test_export_dataset_writes_json_and_csv_for_every_table(self, mock_service):
        service = MagicMock()
        mock_service.from_connection_string.return_value = service

        for table_name in table_names().values():
            table_client = service.get_table_client.return_value
            table_client.list_entities.return_value = [
                {
                    "PartitionKey": "2026-03-01",
                    "RowKey": "status_1",
                    "timestamp": "2026-03-01T12:00:00",
                }
            ]

        with tempfile.TemporaryDirectory() as temp_dir:
            manifest = export_dataset(
                "UseDevelopmentStorage=true",
                temp_dir,
                metropolitan_table="MetropolitanLineDelays",
            )
            destination = Path(temp_dir)

            self.assertEqual(manifest["totalEntities"], 5)
            self.assertEqual(set(manifest["tables"]), set(table_names()))
            self.assertEqual(manifest["missingTables"], [])
            for line_name in table_names():
                self.assertTrue((destination / f"{line_name}.json").exists())
                self.assertTrue((destination / f"{line_name}.csv").exists())

            state = json.loads((destination / "TFLState.json").read_text(encoding="utf-8"))
            self.assertEqual(state[0]["RowKey"], "status_1")


if __name__ == "__main__":
    unittest.main()
