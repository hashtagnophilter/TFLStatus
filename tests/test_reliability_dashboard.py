import hashlib
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "reliability_dashboard.html"
REPORT = ROOT / "analysis" / "reliability-findings-20261127.md"


def embedded_data():
    source = HTML.read_text(encoding="utf-8")
    match = re.search(
        r'<script id="reliability-data" type="application/json">\s*(.*?)\s*</script>',
        source,
        re.DOTALL,
    )
    if not match:
        raise AssertionError("Missing embedded reliability data")
    return json.loads(match.group(1))


class ReliabilityDashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = HTML.read_text(encoding="utf-8")
        cls.data = embedded_data()

    def test_embedded_data_matches_report_snapshot(self):
        digest = hashlib.sha256(REPORT.read_bytes()).hexdigest()
        self.assertEqual(self.data["meta"]["reportSha256"], digest)
        self.assertEqual(self.data["meta"]["sourceReport"], "analysis/reliability-findings-20261127.md")
        self.assertEqual(self.data["meta"]["schemaVersion"], 1)

    def test_all_metric_counts_reconcile_and_ranges_contain_estimates(self):
        rows = self.data["severityShares"] + self.data["timeBands"]
        self.assertEqual(len(self.data["severityShares"]), 9)
        self.assertEqual(len(rows), 36)
        for row in rows:
            with self.subTest(line=row["line"], tier=row["tier"], band=row.get("band")):
                self.assertGreater(row["denominator"], 0)
                self.assertLessEqual(row["numerator"], row["denominator"])
                self.assertAlmostEqual(
                    row["numerator"] / row["denominator"] * 100,
                    row["estimate"],
                    delta=0.11,
                )
                self.assertLessEqual(row["dayLow"], row["estimate"])
                self.assertLessEqual(row["estimate"], row["dayHigh"])
                self.assertLessEqual(row["weekLow"], row["estimate"])
                self.assertLessEqual(row["estimate"], row["weekHigh"])

    def test_every_line_tier_and_band_is_present_once(self):
        line_ids = {line["id"] for line in self.data["lines"]}
        tier_ids = {tier["id"] for tier in self.data["tiers"]}
        bands = {"morning", "evening", "off_peak"}
        self.assertEqual(line_ids, {"metropolitan", "bakerloo", "circle"})
        self.assertEqual(tier_ids, {"any", "severe", "no_service"})
        share_keys = [
            (row["line"], row["tier"]) for row in self.data["severityShares"]
        ]
        band_keys = [
            (row["line"], row["tier"], row["band"]) for row in self.data["timeBands"]
        ]
        self.assertEqual(len(share_keys), len(set(share_keys)))
        self.assertEqual(len(band_keys), len(set(band_keys)))
        for line in line_ids:
            for tier in tier_ids:
                self.assertIn((line, tier), share_keys)
                for band in bands:
                    self.assertIn((line, tier, band), band_keys)

    def test_quality_exception_stays_out_of_line_ranking(self):
        line_ids = {line["id"] for line in self.data["lines"]}
        quality = self.data["quality"]["hammersmithCity"]
        self.assertNotIn("hammersmith-city", line_ids)
        self.assertFalse(quality["rankingEligible"])
        self.assertEqual(quality["usable"], 107741)
        self.assertEqual(quality["expected"], 125400)
        self.assertAlmostEqual(quality["usableShare"], 85.9)

    def test_headline_comparisons_are_preserved(self):
        comparison = self.data["comparisons"]["metropolitanCircleAny"]
        bakerloo = self.data["comparisons"]["bakerlooEveningOffPeakAny"]
        self.assertEqual(comparison["estimate"], 11.9)
        self.assertEqual(comparison["dayLow"], 8.4)
        self.assertEqual(comparison["weekHigh"], 16.3)
        self.assertEqual(bakerloo["estimate"], 9.1)
        self.assertEqual(bakerloo["dayLow"], 5.4)
        self.assertEqual(bakerloo["weekHigh"], 13.1)

    def test_html_is_standalone_and_has_chart_alternatives(self):
        external_refs = re.findall(r'(?:src|href)="(https?://[^"]+)"', self.source)
        self.assertEqual(external_refs, [])
        self.assertIn('id="line-chart"', self.source)
        self.assertIn('id="line-table"', self.source)
        self.assertIn('id="time-chart"', self.source)
        self.assertIn('id="time-table"', self.source)
        self.assertIn('class="skip-link"', self.source)
        self.assertIn("prefers-reduced-motion", self.source)
        self.assertIn("@media print", self.source)

    def test_headings_font_and_display_rules(self):
        heading_matches = re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", self.source, re.DOTALL)
        for heading in heading_matches:
            plain = re.sub(r"<[^>]+>", "", heading).strip()
            self.assertFalse(plain.endswith("."), plain)
        self.assertIn('"Avenir Next"', self.source)
        self.assertIn("Iowan Old Style", self.source)
        self.assertIn("function formatValue(value)", self.source)
        self.assertIn("value.toFixed(1)", self.source)



if __name__ == "__main__":
    unittest.main()
