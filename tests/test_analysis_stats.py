import unittest
from datetime import date

import numpy as np
import pandas as pd

from analysis import stats
from analysis.incident_analysis import NOT_STATED, cause_groups, phase
from analysis.lines_time import commute_minutes, commute_odds, month_outlier, ranking_text, time_bands
from analysis.met_analysis import episode_durations, spread
from analysis.panels import (COMMUTE_HISTOGRAM_COLUMNS, COMMUTE_MINUTES, COMMUTE_SLOTS, PEAK_SLOTS,
                             _met_journey_hit, _windows, met_journey_commutes)
from analysis.quality import hc_bug_signature, status_quality
from analysis.sensitivity import _labels


class StatsHelpersTest(unittest.TestCase):
    def test_holm_matches_hand_calculation(self):
        np.testing.assert_allclose(stats.holm([0.01, 0.04, 0.03, 0.2]), [0.04, 0.09, 0.09, 0.2])

    def test_weighted_median_repeats_values(self):
        self.assertEqual(stats.weighted_median([5, 1, 3], [[0, 2, 1]])[0], 1.0)  # 1, 1, 3
        self.assertEqual(stats.weighted_median([1, 2, 3, 4], [[1, 1, 1, 1]])[0], 2.5)
        self.assertTrue(np.isnan(stats.weighted_median([1, 2], [[0, 0]])[0]))

    def test_resample_weights_draw_whole_blocks(self):
        w = stats.resample_weights(["a", "a", "b", "b", "c", "c"], reps=50, rng=np.random.default_rng(1))
        self.assertTrue((w[:, 0] == w[:, 1]).all() and (w[:, 4] == w[:, 5]).all())
        self.assertTrue((w.sum(axis=1) == 6).all())

    def test_paired_swap_test(self):
        rng = np.random.default_rng(2)
        den = np.full(40, 100)
        self.assertGreater(stats.paired_swap_test(den * 0.2, den, den * 0.2, den, rng=rng), 0.9)
        self.assertLess(stats.paired_swap_test(den * 0.4, den, den * 0.1, den, rng=rng), 0.001)

    def test_replication_verdicts(self):
        def s(e, lo, hi):
            return {"estimate": e, "low": lo, "high": hi}
        full = s(0.08, 0.04, 0.12)
        self.assertEqual(stats.replication(full, s(0.06, 0.01, 0.1), s(0.1, 0.05, 0.15)), "replicated")
        self.assertEqual(stats.replication(full, s(0.01, -0.03, 0.06), s(0.14, 0.08, 0.2)),
                         "same direction in both halves, weaker in one")
        self.assertEqual(stats.replication(full, s(-0.01, -0.05, 0.03), s(0.16, 0.1, 0.2)), "seen in one period only")
        self.assertEqual(stats.replication(full, full, full, adjusted_p=0.2), "no clear difference")
        self.assertEqual(stats.replication(s(0.02, -0.01, 0.05), full, full), "no clear difference")
        self.assertEqual(stats.replication(full, full, s(np.nan, np.nan, np.nan)), "insufficient data")

    def test_rankings_preserve_equal_values(self):
        values = pd.Series({"metropolitan": 0.05, "bakerloo": 0.0, "circle": 0.0})
        self.assertEqual(ranking_text(values), "metropolitan > bakerloo = circle")
        self.assertEqual(ranking_text(values * 0), "metropolitan = bakerloo = circle")

    def test_month_comparison_includes_week_range_and_daily_median(self):
        days = pd.DataFrame({
            "line": ["metropolitan"] * 4,
            "service_date": pd.to_datetime(["2026-06-22", "2026-06-23", "2026-07-06", "2026-07-07"]),
            "week": ["2026-W26", "2026-W26", "2026-W28", "2026-W28"],
            "month": ["2026-06", "2026-06", "2026-07", "2026-07"],
            "den": [600, 600, 600, 600], "any": [60, 120, 300, 420],
        })
        episodes = pd.DataFrame(columns=["line", "service_date", "core_minutes", "first_reason"])
        result = month_outlier(days, episodes, rng=np.random.default_rng(42))
        self.assertAlmostEqual(result["difference"]["estimate"], 0.45)
        self.assertAlmostEqual(result["month_daily"]["average"]["estimate"], 0.6)
        self.assertAlmostEqual(result["month_daily"]["median"]["estimate"], 0.6)
        self.assertEqual(result["difference_week"]["estimate"], result["difference"]["estimate"])
        self.assertLessEqual(result["difference_week"]["low"], result["difference_week"]["high"])
        without_july = month_outlier(days[days["month"] == "2026-06"], episodes, rng=np.random.default_rng(42))
        self.assertTrue(np.isnan(without_july["month_daily"]["median"]["estimate"]))

    def test_no_service_time_bands_keep_tier_and_sample_counts(self):
        dates = pd.to_datetime(["2026-02-02", "2026-02-09", "2026-07-06", "2026-07-13"])
        rows = []
        for day, hits in zip(dates, (0, 10, 20, 0)):
            for band, den in (("am_peak", 90), ("pm_peak", 90), ("off_peak", 420)):
                rows.append({"line": "bakerloo", "service_date": day.date(), "band": band,
                             "den": den, "no_service": hits, "week": day.strftime("%G-W%V"),
                             "half": "Feb-Jun" if day.month < 7 else "Jul-Nov"})
        result = time_bands(pd.DataFrame(rows), np.random.default_rng(42),
                            lines=("bakerloo",), tiers=("no_service",))
        evening = result["shares"].set_index("band").loc["pm_peak"]
        self.assertEqual(evening["tier"], "no_service")
        self.assertEqual((evening["disrupted_slots"], evening["eligible_slots"]), (30, 360))
        self.assertEqual((evening["eligible_days"], evening["zero_days"]), (4, 2))
        self.assertAlmostEqual(evening["estimate"], 30 / 360)


class CommuteWindowTest(unittest.TestCase):
    def test_windows_need_complete_data_and_count_any_hit(self):
        start, end = PEAK_SLOTS["am_peak"]
        windows = end - start - COMMUTE_SLOTS + 1
        ok = np.ones((2, 600), bool)
        hit = np.zeros((2, 600), bool)
        hit[0, start] = True          # only the first window of day 0 contains this slot
        ok[1, end - 1] = False        # day 1 loses the last window
        full, hits = _windows(ok, hit, "am_peak")
        self.assertEqual(full.tolist(), [windows, windows - 1])
        self.assertEqual(hits.tolist(), [1, 0])

    def test_minutes_histogram_omits_incomplete_windows(self):
        start, end = PEAK_SLOTS["am_peak"]
        ok = np.ones((1, 600), bool)
        hit = np.zeros((1, 600), bool)
        hit[0, start:start + 2] = True
        ok[0, start] = False
        full, hits, histogram = _windows(ok, hit, "am_peak", include_minutes=True)
        self.assertEqual(full[0], end - start - COMMUTE_SLOTS)
        self.assertEqual(hits[0], 1)
        self.assertEqual(histogram[0, 0], full[0] - 1)
        self.assertEqual(histogram[0, 1], 1)
        self.assertEqual(histogram[0, 2:].sum(), 0)

    def test_histograms_match_brute_force_for_both_peaks(self):
        rng = np.random.default_rng(2026)
        ok = rng.random((4, 600)) > 0.025
        hit = rng.random((4, 600)) < 0.2
        for band, (start, end) in PEAK_SLOTS.items():
            with self.subTest(band=band):
                counts, hits, histogram = _windows(ok, hit, band, include_minutes=True)
                for day in range(len(ok)):
                    minutes = [int(hit[day, i:i + COMMUTE_SLOTS].sum()) for i in
                               range(start, end - COMMUTE_SLOTS + 1) if ok[day, i:i + COMMUTE_SLOTS].all()]
                    expected = np.bincount(minutes, minlength=COMMUTE_SLOTS + 1)
                    np.testing.assert_array_equal(histogram[day], expected)
                    self.assertEqual(counts[day], len(minutes))
                    self.assertEqual(hits[day], sum(value > 0 for value in minutes))

    def test_commute_ranges_resample_days_and_weeks(self):
        dates = pd.to_datetime(["2026-02-02", "2026-02-03", "2026-02-09", "2026-02-10"])
        frame = pd.DataFrame({
            "line": "metropolitan", "journey": "whole line", "band": "am_peak",
            "service_date": dates, "windows": [10, 10, 10, 10], "hit": [1, 2, 8, 9],
        })
        expected_rng = np.random.default_rng(42)
        day = stats.bootstrap_ratio(frame["hit"], frame["windows"], dates, rng=expected_rng)
        weeks = dates.strftime("%G-W%V")
        week = stats.bootstrap_ratio(frame["hit"], frame["windows"], weeks, rng=expected_rng)
        result = commute_odds(frame, np.random.default_rng(42)).iloc[0]
        self.assertAlmostEqual(result["share"], 0.5)
        self.assertEqual((result["low"], result["high"]), (day["low"], day["high"]))
        self.assertEqual((result["week_low"], result["week_high"]), (week["low"], week["high"]))

    def test_window_weighted_minutes_and_block_bootstrap(self):
        dates = pd.to_datetime(["2026-02-02", "2026-02-03", "2026-02-09", "2026-02-10"])
        histogram = np.zeros((4, len(COMMUTE_MINUTES)), dtype=int)
        histogram[0, :2] = [2, 1]
        histogram[1, [0, 2]] = 1
        histogram[2, -1] = 2
        histogram[3, 0] = 2
        frame = pd.DataFrame(histogram, columns=COMMUTE_HISTOGRAM_COLUMNS)
        frame["line"], frame["journey"], frame["band"] = "bakerloo", "whole line", "am_peak"
        frame["service_date"], frame["week"] = dates, dates.strftime("%G-W%V")
        frame["windows"], frame["hit"] = histogram.sum(axis=1), histogram[:, 1:].sum(axis=1)
        actual = commute_minutes(frame, np.random.default_rng(42)).iloc[0]
        self.assertEqual((actual["windows"], actual["disrupted_minutes_total"], actual["zero_windows"]), (9, 126, 5))
        self.assertEqual((actual["mean_minutes"], actual["median_minutes"]), (14.0, 0.0))

        rng = np.random.default_rng(42)
        for label, blocks in (("", dates), ("_week", dates.strftime("%G-W%V"))):
            samples = stats.resample_weights(blocks, rng=rng) @ histogram
            means = samples @ np.asarray(COMMUTE_MINUTES) / samples.sum(axis=1)
            medians = stats.weighted_median(COMMUTE_MINUTES, samples)
            self.assertEqual((actual[f"mean{label}_low"], actual[f"mean{label}_high"]), stats.interval(means))
            self.assertEqual((actual[f"median{label}_low"], actual[f"median{label}_high"]), stats.interval(medians))

        frame.loc[0, "windows"] += 1
        with self.assertRaisesRegex(ValueError, "does not match complete windows"):
            commute_minutes(frame, np.random.default_rng(42))


class MetJourneyTest(unittest.TestCase):
    def test_only_the_affected_spur_matches(self):
        reason = "No service between Chalfont & Latimer and Amersham due to a signal failure."
        self.assertFalse(_met_journey_hit(reason, "Part Suspended", "Chesham - Baker Street", "am_peak"))
        self.assertTrue(_met_journey_hit(reason, "Part Suspended", "Amersham - Baker Street", "am_peak"))
        shared = "Minor delays between Chalfont & Latimer and Chorleywood due to a signal failure."
        self.assertTrue(_met_journey_hit(shared, "Minor Delays", "Chesham - Baker Street", "am_peak"))

    def test_rest_of_line_station_and_direction(self):
        rest = ("No service between Chalfont & Latimer and Amersham. "
                "MINOR DELAYS on the rest of the line.")
        self.assertTrue(_met_journey_hit(rest, "Part Suspended", "Chesham - Baker Street", "am_peak"))
        self.assertFalse(_met_journey_hit(rest, "Part Suspended", "Chesham - Baker Street", "am_peak",
                                          tier="severe"))
        station = "Minor delays at Chalfont & Latimer due to a signal failure."
        self.assertTrue(_met_journey_hit(station, "Minor Delays", "Chesham - Baker Street", "am_peak"))
        one_way = "No service between Chalfont & Latimer and Chesham northbound only."
        self.assertFalse(_met_journey_hit(one_way, "Part Suspended", "Chesham - Baker Street", "am_peak"))
        self.assertTrue(_met_journey_hit(one_way, "Part Suspended", "Chesham - Baker Street", "pm_peak"))
        self.assertTrue(_met_journey_hit(one_way, "Part Suspended", "Chesham - Baker Street", "am_peak",
                                         any_direction=True))
        directional_rest = ("Minor delays between Chesham and Baker Street northbound only. "
                            "SEVERE DELAYS on the rest of the line.")
        self.assertTrue(_met_journey_hit(directional_rest, "Severe Delays", "Chesham - Baker Street", "am_peak",
                                         tier="severe"))
        self.assertFalse(_met_journey_hit(directional_rest, "Severe Delays", "Chesham - Baker Street", "pm_peak",
                                          tier="severe"))
        self.assertTrue(_met_journey_hit(directional_rest, "Severe Delays", "Chesham - Baker Street", "pm_peak",
                                         any_direction=True, tier="severe"))

    def test_partial_location_free_clause_is_included_in_sensitivity_only(self):
        reason = ("Severe delays due to train cancellations and MINOR DELAYS between "
                  "Harrow-on-the-Hill and Uxbridge due to a signal failure.")
        self.assertFalse(_met_journey_hit(reason, "Severe Delays", "Watford - Baker Street", "am_peak"))
        self.assertTrue(_met_journey_hit(reason, "Severe Delays", "Watford - Baker Street", "am_peak",
                                         unspecified_whole_line=True))

    def test_window_counts_use_edges_not_the_coarse_section(self):
        slots = pd.DataFrame({
            "line": "metropolitan", "service_date": date(2026, 2, 10), "slot_index": np.arange(600),
            "hour": 6, "time_band": "am_peak", "imputation_status": "observed", "excluded": False,
            "disrupted": False, "core": False, "line_tier": "none", "reason": "", "status": "Good Service",
        })
        i = PEAK_SLOTS["am_peak"][0]
        slots.loc[i, ["disrupted", "core", "line_tier", "reason", "status"]] = [
            True, True, "no_service",
            "No service between Chalfont & Latimer and Amersham due to a signal failure.", "Part Suspended"]
        rows = met_journey_commutes(slots)
        morning = rows[rows["band"] == "am_peak"].set_index("journey")
        self.assertEqual(morning.loc["Chesham - Baker Street", "hit"], 0)
        self.assertEqual(morning.loc["Amersham - Baker Street", "hit"], 1)
        self.assertEqual(morning.loc["Chesham - Baker Street", "windows_0m"], 61)
        self.assertEqual(morning.loc["Amersham - Baker Street", "windows_2m"], 1)


class SectionDurationTest(unittest.TestCase):
    def test_episode_minutes_weight_episodes_and_resample_empty_days(self):
        dates = pd.to_datetime(["2026-02-02", "2026-02-03", "2026-02-09", "2026-02-10"]).date
        episodes = pd.DataFrame({
            "section": ["uxbridge"] * 3, "service_date": [dates[0], dates[0], dates[2]],
            "core_minutes": [20, 80, 40],
        })
        days = pd.DataFrame({"service_date": dates})
        actual = episode_durations(episodes, days, np.random.default_rng(42)).set_index("section")
        uxbridge = actual.loc["uxbridge"]
        self.assertEqual((uxbridge["episodes"], uxbridge["core_minutes_total"]), (3, 140))
        self.assertAlmostEqual(uxbridge["mean_minutes"], 140 / 3)
        self.assertEqual(uxbridge["median_minutes"], 40)
        expected = stats.bootstrap_mean_median(
            episodes["core_minutes"], episodes["service_date"], rng=np.random.default_rng(42), unit_blocks=dates)
        self.assertEqual((uxbridge["mean_low"], uxbridge["mean_high"]),
                         (expected["average"]["low"], expected["average"]["high"]))
        self.assertTrue(np.isnan(actual.loc["city", "median_minutes"]))

    def test_spread_counts_later_named_sections_not_just_percentages(self):
        slots = pd.DataFrame({
            "line": ["metropolitan"] * 8,
            "episode_id": ["a", "a", "a", "b", "b", "c", "c", "d"],
            "core": [True] * 8,
            "sections": [{}, {"watford": "minor"}, {"city": "minor"},
                         {"uxbridge": "minor"}, {"uxbridge": "severe"},
                         {"city": "minor"}, {"watford": "minor"},
                         {"city": "minor", "uxbridge": "minor"}],
        })
        result = spread(slots).set_index("start")
        self.assertEqual((result.loc["branch only", "episodes"], result.loc["branch only", "spread_count"]), (2, 1))
        self.assertEqual((result.loc["trunk only", "episodes"], result.loc["trunk only", "spread_count"]), (1, 1))
        self.assertEqual(result.loc["branch and trunk", "spread_count"], 0)


class CauseGroupTest(unittest.TestCase):
    def test_real_reasons(self):
        self.assertEqual(cause_groups("Metropolitan Line: Minor delays between Harrow-on-the-Hill and Uxbridge "
                                      "due to an earlier signal failure at Rayners Lane. GOOD SERVICE on the rest "
                                      "of the line."), ("signals",))
        self.assertEqual(cause_groups("Circle Line: Severe delays due to train cancellations."),
                         ("train cancellations (no reason given)",))
        self.assertEqual(cause_groups("Bakerloo Line: Minor delays due to a faulty train and a customer incident."),
                         ("train faults", "customer and trespass incidents"))
        self.assertEqual(cause_groups("Metropolitan Line: Minor delays."), (NOT_STATED,))

    def test_phase(self):
        self.assertEqual(phase("Minor delays while we fix a signal failure at Baker Street."), "problem being fixed")
        self.assertEqual(phase("Minor delays due to an earlier faulty train."), "recovering after an earlier problem")
        self.assertEqual(phase("Severe delays due to train cancellations."), "not stated")


class RecountLabelTest(unittest.TestCase):
    def test_gap_filled_rows_take_causes_from_both_sides(self):
        rows = [{"reason": "Minor delays due to strike action.", "status": "Minor Delays"},
                {"reason": "", "status": "Minor Delays"},
                {"reason": "Minor delays due to a signal failure.", "status": "Minor Delays"}]
        labels = _labels(rows, {})
        self.assertEqual(labels[0], {"strike"})
        self.assertEqual(labels[1], {"strike", "unplanned"})
        self.assertEqual(labels[2], {"unplanned"})


class HcGapScenarioTest(unittest.TestCase):
    def test_selected_gap_scenario_is_not_called_an_upper_bound(self):
        slots = pd.DataFrame({
            "line": ["hammersmith-city"] * 5, "slot": range(5), "observed": [True, True, False, False, False],
            "status": ["Good Service", "Minor Delays", None, None, None],
            "imputation_status": ["observed", "observed", "missing", "missing", "missing"],
            "disrupted": [False, True, False, False, False],
        })
        gaps = pd.DataFrame({
            "line": ["hammersmith-city"] * 2, "decision": ["missing_long"] * 2,
            "scope": ["this line only"] * 2, "left_status": ["Good Service", "Minor Delays"],
            "right_status": ["Good Service", "Good Service"], "missing_slots": [2, 1],
        })
        result = hc_bug_signature(slots, gaps)
        self.assertEqual(result["recordedDisruptedShare"], 0.5)
        self.assertEqual(result["selectedGapScenarioShare"], 0.75)
        self.assertEqual(result["fullWindowMinimumAssumingFilled"], 0.2)
        self.assertEqual(result["fullWindowMaximumAssumingFilled"], 0.8)
        self.assertNotIn("reconstructedDisruptedShareUpper", result)


class StatusQualityTest(unittest.TestCase):
    def test_nonstandard_statuses_remain_visible_and_have_separate_sensitivity(self):
        frame = pd.DataFrame({
            "line": ["metropolitan"] * 7, "service_date": [date(2026, 2, 10)] * 7,
            "category": ["good", "minor_delays", "special_or_reduced", "special_or_reduced",
                         "service_closed", "unknown", "missing"],
            "imputation_status": ["observed"] * 6 + ["missing"], "excluded": [False] * 7,
            "core": [False, True, False, False, False, False, False],
            "reason": ["", "Minor delays.", "Planning to take strike action.", "No service clockwise.", "", "", ""],
        })
        result = status_quality(frame, {"sharedFirst": date(2026, 2, 10)})
        counts = result["categories"].set_index("line").loc["metropolitan"]
        self.assertEqual((counts["special_or_reduced"], counts["service_closed"], counts["unknown"]), (2, 1, 1))
        self.assertEqual((result["specialOrReducedMentionStrike"], result["specialOrReducedSlots"]), (1, 2))
        self.assertEqual(result["specialOrReducedPlanningStrike"], 1)
        self.assertEqual(result["specialOrReducedNonStrikeNoService"], 1)
        sensitivity = result["nonstandardSensitivity"].iloc[0]
        self.assertEqual((sensitivity["core_slots"], sensitivity["eligible_slots"], sensitivity["nonstandard_slots"]),
                         (1, 6, 4))
        self.assertEqual((sensitivity["primary"], sensitivity["excluding_nonstandard"]), (1 / 6, 0.5))
        self.assertEqual(sensitivity["all_nonstandard_disrupted"], 5 / 6)
        self.assertEqual((sensitivity["nonstandard_core_slots"], sensitivity["nonstandard_excluded_slots"]), (0, 0))
        frame.loc[0, "category"] = "new_unreported_category"
        with self.assertRaisesRegex(ValueError, "Unreported status categories"):
            status_quality(frame, {"sharedFirst": date(2026, 2, 10)})


if __name__ == "__main__":
    unittest.main()
