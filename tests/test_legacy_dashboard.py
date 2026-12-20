import hashlib
import json
import re
import unittest
from pathlib import Path

import pandas as pd

from analysis.build_legacy_dashboard import BANDS, LINES, build_payload

ROOT = Path(__file__).resolve().parents[1]


class LegacyDashboardTests(unittest.TestCase):
    def test_aggregate_respects_missing_exclusions_and_episode_boundaries(self):
        records = []
        for line in LINES:
            for index in range(6):
                records.append({
                    "line": line, "service_date": "2026-02-10", "slot_index": index,
                    "hour": 6 if index < 3 else (16 if index < 5 else 20),
                    "time_band": "am_peak" if index < 3 else ("pm_peak" if index < 5 else "off_peak"),
                    "imputation_status": "missing_long" if index == 3 else "observed",
                    "excluded": index == 2, "core": index in (0, 1, 4),
                    "line_tier": {0: "any", 1: "severe_or_worse", 4: "no_service"}.get(index, "none"),
                    "episode_id": "first" if index in (0, 1) else ("second" if index == 4 else None),
                })
        slots = pd.DataFrame(records)
        shares = pd.DataFrame([
            {"line": line, "tier": "any", "estimate": 0.75, "disrupted_slots": 3, "eligible_slots": 4,
             "day_low": 0.5, "day_high": 0.9, "week_low": 0.4, "week_high": 1.0}
            for line in LINES
        ])
        bands = pd.DataFrame([
            {"line": line, "tier": "any", "band": band, "estimate": estimate,
             "disrupted_slots": numerator, "eligible_slots": denominator}
            for line in LINES
            for band, estimate, numerator, denominator in (
                ("am_peak", 1, 2, 2), ("pm_peak", 1, 1, 1), ("off_peak", 0, 0, 1))
        ])
        episodes = pd.DataFrame([
            {"line": line, "service_date": "2026-02-10", "core_minutes": minutes}
            for line in LINES for minutes in (4, 2)
        ])
        causes = pd.DataFrame([{"line": line, "cause": "signals", "minutes": 6} for line in LINES])
        payload = build_payload(slots, episodes, shares, bands, causes, "2026-02-10", "2026-02-10")
        self.assertEqual(payload["reliability"]["metropolitan"]["disrupted_pct"], 75)
        self.assertEqual(payload["calendarData"][0]["value"], 18)
        self.assertEqual(payload["calendarData"][0]["missing"], 3)
        self.assertEqual(payload["causeValues"], [18])
        self.assertEqual(payload["peakOffpeak"]["bakerloo"][BANDS["off_peak"]], 0)
        self.assertEqual(payload["correlation"]["metropolitan"]["circle"], 100)
        self.assertEqual(payload["escalations"]["metropolitan"], {"Minor / other → Severe delays": 1})
        self.assertEqual(payload["streakDist"]["circle"]["0"], 2)
        slots.loc[(slots.line == "circle") & (slots.slot_index == 3), "hour"] = 17
        result = build_payload(slots, episodes, shares, bands, causes, "2026-02-10", "2026-02-10")
        empty_hour = next(row for row in result["heatmapData"]["circle"] if row["x"] == 17)
        self.assertIsNone(empty_hour["v"])
        bands.loc[(bands.line == "circle") & (bands.band == "off_peak"), "eligible_slots"] = 2
        with self.assertRaisesRegex(ValueError, "time band"):
            build_payload(slots, episodes, shares, bands, causes, "2026-02-10", "2026-02-10")

    def test_embedded_snapshot_matches_report_and_excludes_hc(self):
        html = (ROOT / "tfl_status_dashboard.html").read_text(encoding="utf-8")
        payload = json.loads(re.search(r"const reviewedData = (.*);\n", html).group(1))
        self.assertEqual(payload["reportSha256"], hashlib.sha256(
            (ROOT / "analysis/reliability-findings-20261127.md").read_bytes()).hexdigest())
        self.assertIn('href="./analysis/reliability-findings-20261127.md"', html)
        self.assertEqual(set(payload["reliability"]), set(LINES))
        self.assertEqual(payload["range"], {"from": "2026-02-10", "to": "2026-11-27"})
        self.assertEqual(payload["reliability"]["metropolitan"]["disrupted"], 30941)
        self.assertEqual(payload["peakOffpeak"]["bakerloo"][BANDS["pm_peak"]], 25.0)
        self.assertEqual(sum(payload["streakDist"]["bakerloo"].values()), 253)
        self.assertEqual(payload["hammersmithCityCoverage"]["usable"], 107741)
        self.assertEqual(len(payload["calendarData"]), 209)
        self.assertIn("weekMap[w] ?? null", html)
        self.assertIn("getUTCDay()", html)


if __name__ == "__main__":
    unittest.main()
