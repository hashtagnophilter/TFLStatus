import unittest
from datetime import datetime, timedelta, timezone

from analysis.clean import SLOTS_PER_DAY, clean
from analysis.incidents import build, cause_labels
from analysis.load import LINES

MONDAY = datetime(2026, 3, 2, 5, tzinfo=timezone.utc)  # 05:00 London (GMT)
STRIKE_A = "Metropolitan Line: Minor delays between Baker Street and Aldgate due to strike action."
STRIKE_B = "Metropolitan Line: Severe delays between Baker Street and Aldgate due to strike action."
UXBRIDGE = "Metropolitan Line: Minor delays between Harrow-on-the-Hill and Uxbridge due to train cancellations."
SUSPENDED = "Metropolitan Line: No service between Harrow-on-the-Hill and Uxbridge while we fix a signal failure."
LATE = "Metropolitan Line: Minor delays due to a late finish of engineering work."


def met_status(i):
    """Slot index -> (status, reason); None means no check arrived."""
    if i < 10:
        return "Severe Delays", "Metropolitan Line: Severe delays between Harrow-on-the-Hill and Watford due to a signal failure."
    if 20 <= i < 30:
        return "Minor Delays", STRIKE_A
    if i in (30, 31, 60, 61, 131, 132) or 90 <= i < 110:
        return None, None
    if 32 <= i < 40:
        return "Severe Delays", STRIKE_B
    if 50 <= i < 60:
        return "Minor Delays", UXBRIDGE
    if 62 <= i < 70:
        return "Severe Delays", "Metropolitan Line: Severe delays due to train cancellations."
    if 80 <= i < 120:
        return "Part Suspended", SUSPENDED
    if i == 130:
        return "Minor Delays", "Metropolitan Line: Minor delays due to strike action."
    if i == 133:
        return "Minor Delays", "Metropolitan Line: Minor delays due to earlier strike action."
    if i >= 590:
        return "Minor Delays", LATE
    return "Good Service", ""


def poll(line, ts, status, reason=""):
    return {"PartitionKey": line, "RowKey": f"status_{int(ts.timestamp())}",
            "timestamp": ts.replace(tzinfo=None).isoformat(), "previous_status": status, "reason": reason,
            "severity": 10}


def delay(line, start, end, severity, source=None):
    row = {"PartitionKey": start.date().isoformat(), "RowKey": f"{line}_{int(start.timestamp())}",
           "start_time": start.replace(tzinfo=None).isoformat(), "end_time": end.replace(tzinfo=None).isoformat(),
           "duration_minutes": int((end - start).total_seconds() // 60), "ended_by": "", "end_estimated": False,
           "reason": "", "severity": severity, "description": "", "affected_stops": "[]"}
    if source:
        row["source"] = source
    return row


def at(i):
    return MONDAY + timedelta(minutes=2 * i)


def fixture():
    polls = []
    for line in LINES:
        polls.append(poll(line, MONDAY + timedelta(days=1), "Good Service"))  # makes Monday a complete day
        for i in range(SLOTS_PER_DAY):
            status, reason = met_status(i) if line == "metropolitan" else ("Good Service", "")
            if status:
                polls.append(poll(line, at(i), status, reason))
    delays = {line: [] for line in LINES}
    delays["metropolitan"] = [
        delay("metropolitan", MONDAY - timedelta(minutes=30), at(10), "Severe Delays"),  # overnight, carries on
        delay("metropolitan", at(20), at(32), "Minor Delays"),
        delay("metropolitan", at(32), at(40), "Severe Delays"),
        delay("metropolitan", at(45), at(46), "Minor Delays"),  # start slot is Good Service
        delay("metropolitan", MONDAY - timedelta(days=1), MONDAY - timedelta(days=1, minutes=-10), "Minor Delays"),  # Sunday, before the window
    ]
    delays["hammersmith-city"] = [delay("hammersmith-city", at(300), at(310), "unknown delay", "backfill-hc-gap")]
    return polls, delays


class CauseLabelTests(unittest.TestCase):
    def test_real_wording(self):
        cases = {
            "Bakerloo Line: Severe delays due to strike action. Service is operating every 10 minutes.":
                (("strike",), True),
            "Metropolitan Line: Minor delays due to earlier strike action.": (("strike_recovery",), True),
            "Hammersmith and City Line: Minor delays due to the earlier strike action.": (("strike_recovery",), True),
            "Circle Line: Minor delays following a late finish of engineering work.": (("late_finish",), True),
            "Metropolitan Line: Severe delays between Wembley Park and Aldgate following emergency engineering work "
            "at West Hampstead.": (("unplanned",), True),
            "Metropolitan Line: Severe delays due train cancellations.": (("unplanned",), True),
            "Metropolitan Line: Minor delays.": (("unplanned",), False),
            "Circle Line: Suspended while we fix a signal failure. Service is not due to resume until 10:00.":
                (("unplanned",), True),
            "Metropolitan Line: No service between Baker Street and Aldgate due to strike action and SEVERE DELAYS "
            "between Moor Park and Chesham/Amersham while we remove an obstruction from the track.":
                (("strike", "unplanned"), True),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(cause_labels(text, "Severe Delays"), expected)

    def test_planned_needs_a_dated_notice_not_just_a_part_closure_status(self):
        notice = "BAKERLOO LINE: Good Friday, 3 April, no service between Stonebridge Park and Harrow & Wealdstone."
        self.assertEqual(cause_labels(notice, "Part Closure")[0], ("planned",))
        undated = "Bakerloo Line: No service between Stonebridge Park and Harrow & Wealdstone."
        self.assertEqual(cause_labels(undated, "Part Closure")[0], ("unplanned",))


class IncidentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        polls, delays = fixture()
        cls.out = build(clean(polls), delays)
        e = cls.out["episodes"]
        cls.met = e[e["line"] == "metropolitan"].set_index("episode_id")
        s = cls.out["slots"]
        cls.slots = s[s["line"] == "metropolitan"].set_index("slot_index")

    def test_minutes_reconcile_with_slots(self):
        s, e = self.out["slots"], self.out["episodes"]
        self.assertEqual(e["disrupted_minutes"].sum(), 2 * s["disrupted"].sum())
        self.assertEqual((e["elapsed_minutes"] - e["disrupted_minutes"]).sum(), e["bridged_minutes"].sum())

    def test_short_gap_between_two_disrupted_statuses_is_bridged(self):
        ep = self.met.loc["metropolitan/2026-03-02/020"]
        self.assertEqual((ep["elapsed_minutes"], ep["disrupted_minutes"], ep["bridged_minutes"]), (40, 36, 4))
        self.assertEqual(ep["status_sequence"], "Minor Delays>Severe Delays")
        self.assertEqual(ep["cause_labels"], "strike")
        self.assertEqual(ep["core_minutes"], 0)

    def test_episode_boundaries(self):
        first = self.met.loc["metropolitan/2026-03-02/000"]
        self.assertEqual((first["started_after"], first["start_censored"]), ("already disrupted at 05:00", True))
        before, after = self.met.loc["metropolitan/2026-03-02/080"], self.met.loc["metropolitan/2026-03-02/110"]
        self.assertEqual((before["ended_by"], before["end_estimated"]), ("not observed (gap)", True))
        self.assertEqual((after["started_after"], after["start_censored"]), ("not observed (gap)", True))
        last = self.met.loc["metropolitan/2026-03-02/590"]
        self.assertEqual((last["ended_by"], last["end_local"], last["cause_labels"]),
                         ("end of service day (01:00)", "01:00", "late_finish"))
        self.assertEqual(last["core_minutes"], 20)

    def test_filled_slots_with_changed_message_take_causes_from_both_sides(self):
        filled = self.slots.loc[[131, 132]]
        self.assertTrue((filled["imputation_status"] == "filled").all())
        self.assertEqual(set(filled["cause_labels"]), {"strike+strike_recovery"})
        self.assertTrue(filled["core"].all())  # mixed: recovery delays count as normal disruption

    def test_strike_time_is_excluded_but_recovery_is_core(self):
        self.assertTrue(self.slots.loc[130, "excluded"])
        self.assertFalse(self.slots.loc[130, "core"])
        self.assertTrue(self.slots.loc[133, "core"])
        self.assertFalse(self.slots.loc[133, "excluded"])

    def test_section_episodes_bridge_only_when_the_section_is_named_on_both_sides(self):
        se = self.out["section_episodes"].set_index(["section", "episode_id"])
        city = se.loc[("city", "metropolitan/2026-03-02/020")]
        self.assertEqual((city["elapsed_minutes"], city["affected_minutes"], city["worst_severity"]), (40, 36, "severe"))
        uxbridge = se.loc[("uxbridge", "metropolitan/2026-03-02/050")]
        self.assertEqual((uxbridge["elapsed_minutes"], uxbridge["ended_by"]), (20, "not observed (gap)"))
        self.assertEqual(self.met.loc["metropolitan/2026-03-02/050", "elapsed_minutes"], 40)

    def test_lineage_accounts_for_every_row_once(self):
        rows = self.out["lineage"].set_index("start_time")
        self.assertEqual(len(rows), 6)
        outcome = lambda i: rows.loc[at(i).replace(tzinfo=None).isoformat(), "outcome"]  # noqa: E731
        self.assertEqual(outcome(20), "mapped to episode")
        self.assertEqual(outcome(45), "in window but start slot not disrupted")
        overnight = rows.loc[(MONDAY - timedelta(minutes=30)).replace(tzinfo=None).isoformat()]
        self.assertEqual((overnight["outcome"], overnight["episodes_touched"]),
                         ("outside window: overnight", "metropolitan/2026-03-02/000"))
        self.assertEqual(rows.loc[(MONDAY - timedelta(days=1)).replace(tzinfo=None).isoformat(), "outcome"],
                         "outside window: before line's first complete day")
        self.assertEqual(rows.loc[at(300).replace(tzinfo=None).isoformat(), "outcome"],
                         "no poll evidence (H&C gap estimate)")
        ep = self.met.loc["metropolitan/2026-03-02/020"]
        self.assertEqual((ep["delay_rows"], ep["delay_rows_carried_in"]), (2, 0))
        self.assertEqual(self.met.loc["metropolitan/2026-03-02/000", "delay_rows_carried_in"], 1)


if __name__ == "__main__":
    unittest.main()
