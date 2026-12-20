import unittest

from analysis.disruption_scatter import attach_composition, render, select_episodes


class DisruptionScatterTest(unittest.TestCase):
    def episode(self, **overrides):
        return {
            "episode_id": "met/1", "line": "metropolitan", "service_date": "2026-02-10", "core_minutes": "20",
            "elapsed_minutes": "30", "start_local": "08:00", "start_censored": "False",
            "end_estimated": "True", "cause_labels": "unplanned", **overrides,
        }

    def test_selects_shared_date_core_episodes_and_preserves_caveats(self):
        rows = [
            self.episode(), self.episode(line="hammersmith-city"),
            self.episode(service_date="2026-02-09"), self.episode(service_date="2026-12-17"),
            self.episode(core_minutes="0"),
        ]
        result = select_episodes(rows, "2026-02-10", "2026-12-16")
        self.assertEqual(len(result), 1)
        self.assertEqual((result[0]["minutes"], result[0]["elapsed"]), (20, 30))
        self.assertFalse(result[0]["start_uncertain"])
        self.assertTrue(result[0]["end_uncertain"])

    def test_strike_label_is_distinct_from_recovery_and_handles_mixed_causes(self):
        rows = [self.episode(cause_labels=labels) for labels in (
            "strike", "strike+unplanned", "strike+strike_recovery", "strike_recovery", "unplanned")]
        result = select_episodes(rows, "2026-02-10", "2026-12-16")
        self.assertEqual([row["direct_strike"] for row in result], [True, True, True, False, False])
        self.assertEqual([row["strike_recovery"] for row in result], [False, False, True, True, False])

    def test_composition_uses_only_core_slots_and_reconciles_episode_minutes(self):
        rows = [self.episode(core_minutes="6")]
        episodes = select_episodes(rows, "2026-02-10", "2026-12-16")
        base = {"line": "metropolitan", "service_date": "2026-02-10", "episode_id": "met/1"}
        slots = [
            {**base, "core": "True", "line_tier": "any"},
            {**base, "core": "True", "line_tier": "severe_or_worse"},
            {**base, "core": "True", "line_tier": "no_service"},
            {**base, "core": "False", "line_tier": "no_service"},
        ]
        attach_composition(episodes, slots, "2026-02-10", "2026-12-16")
        self.assertEqual(episodes[0]["composition"], {"minor_other": 2, "severe": 2, "no_service": 2})
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            attach_composition(episodes, slots[:-2], "2026-02-10", "2026-12-16")
        with self.assertRaisesRegex(ValueError, "no matching episode"):
            attach_composition(episodes, [{**slots[0], "episode_id": "unknown"}], "2026-02-10", "2026-12-16")

    def test_embedded_data_cannot_close_script(self):
        page = render("<script>const data = __EPISODE_DATA__;</script>",
                      [{"start": "</script>"}], "2026-02-10", "2026-12-16")
        self.assertNotIn('"</script>"', page)
        self.assertIn(r"\u003c/script>", page)


if __name__ == "__main__":
    unittest.main()
