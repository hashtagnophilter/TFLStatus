import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard.build import build_preview, import_history, main
from dashboard.metrics import LINES, parse_utc
from tests.test_dashboard_metrics import NOW, poll


class PreviewBuildTests(unittest.TestCase):
    def test_invalid_cli_paths_fail_before_any_import(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("sys.argv", [
                "dashboard.build", "--download", "--output-dir", directory,
                "--cache-dir", str(Path(directory) / "raw"),
            ]), patch("dashboard.build.import_history") as download:
                with self.assertRaises(SystemExit):
                    main()
            download.assert_not_called()

    def test_preview_cannot_expose_private_cache_as_part_of_the_site(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for cache, output in [(root / "cache", root), (root, root / "site"), (root, root)]:
                with self.subTest(cache=cache, output=output):
                    with self.assertRaisesRegex(ValueError, "separate, non-nested"):
                        build_preview(cache, output, NOW)

    def test_existing_import_is_not_silently_downloaded_again(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "import.json").write_text("{}")
            with patch("dashboard.build.TableServiceClient") as service:
                with self.assertRaisesRegex(ValueError, "import already exists"):
                    import_history("private-connection", cache, NOW)
            service.from_connection_string.assert_not_called()

    def test_cached_build_reuses_local_inputs_without_any_azure_call(self):
        with tempfile.TemporaryDirectory() as directory:
            cache, output = Path(directory) / "cache", Path(directory) / "output"
            cache.mkdir()
            (cache / "import.json").write_text(json.dumps({
                "schemaVersion": 1, "cutoffExclusive": "2026-11-28T01:00:00Z",
            }))
            (cache / "delays.json").write_text("{}")
            for line, _, _ in LINES:
                (cache / f"{line}.ndjson").write_text(json.dumps(poll("2026-11-23T05:00:00Z", line=line)) + "\n")
            with patch("dashboard.build.TableServiceClient") as service:
                first = build_preview(cache, output, NOW)
                second = build_preview(cache, output, NOW)
            service.from_connection_string.assert_not_called()
            self.assertEqual(first, second)
            self.assertEqual(json.loads((output / "snapshot.json").read_text()), first)

    def test_stale_private_import_preserves_existing_published_output(self):
        with tempfile.TemporaryDirectory() as directory:
            cache, output = Path(directory) / "cache", Path(directory) / "output"
            cache.mkdir()
            output.mkdir()
            old = '{"previous":"valid"}'
            (output / "snapshot.json").write_text(old)
            (cache / "import.json").write_text(json.dumps({
                "schemaVersion": 1, "cutoffExclusive": "2026-11-21T01:00:00Z",
            }))
            with self.assertRaisesRegex(ValueError, "does not cover"):
                build_preview(cache, output, parse_utc("2026-11-30T15:00:00Z"))
            self.assertEqual((output / "snapshot.json").read_text(), old)


if __name__ == "__main__":
    unittest.main()
