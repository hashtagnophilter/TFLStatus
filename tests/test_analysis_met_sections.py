import csv
import unittest
from pathlib import Path

import pandas as pd

from analysis.cp4_section_check import drift, parse_unique, read_summary
from analysis.met_sections import ALL_SECTIONS, describe, footprint, parse_reason, route_edges, route_sections, tier

GOLD = Path(__file__).parent / "fixtures" / "met_sections_gold.csv"

PREFIX = "Metropolitan Line: "


def parse(text, status="Minor Delays"):
    return parse_reason(PREFIX + text, status)


class RouteTests(unittest.TestCase):
    def test_branch_routes_follow_the_station_graph(self):
        self.assertEqual(route_sections("Moor Park", "Watford"), {"watford"})
        self.assertEqual(route_sections("Harrow-on-the-Hill", "Chesham"), {"north_trunk", "amersham", "chesham"})
        self.assertEqual(route_sections("Aldgate", "Harrow-on-the-Hill"), {"city", "inner_trunk", "outer_trunk"})

    def test_chiltern_spurs_do_not_share_an_edge(self):
        chesham = route_edges("Chesham", "Baker Street")
        amersham_spur = route_edges("Chalfont & Latimer", "Amersham")
        shared_trunk = route_edges("Chalfont & Latimer", "Chorleywood")
        self.assertFalse(chesham & amersham_spur)
        self.assertTrue(chesham & shared_trunk)
        self.assertEqual(route_edges("Baker Street", "Chesham"), chesham)

    def test_rest_of_line_is_complemented_at_edge_level(self):
        p = parse("No service between Chalfont & Latimer and Amersham. MINOR DELAYS on the rest of the line.")
        no_service, rest = p.clauses
        self.assertEqual(no_service.edges, set(route_edges("Chalfont & Latimer", "Amersham")))
        self.assertFalse(rest.edges & no_service.edges)
        self.assertTrue(rest.edges & route_edges("Chesham", "Baker Street"))

    def test_slash_destinations_and_rest_of_line(self):
        p = parse("Severe delays between Harrow-on-the-Hill and Amersham/Chesham/Watford due to an earlier fire "
                  "alert at Northwood. GOOD SERVICE on the rest of the line.", "Severe Delays")
        self.assertEqual(p.status, "full")
        self.assertEqual(p.sections, {s: "severe" for s in ("north_trunk", "watford", "amersham", "chesham")})
        self.assertEqual(p.cause_stations, ["Northwood"])

    def test_rest_of_line_takes_every_section_not_named(self):
        p = parse("No service between Baker Street and Aldgate and MINOR DELAYS on the rest of the line due to "
                  "strike action.")
        self.assertEqual(p.sections["city"], "no_service")
        self.assertEqual({s for s, v in p.sections.items() if v == "minor"}, set(ALL_SECTIONS) - {"city"})

    def test_list_without_and_runs_from_first_station(self):
        p = parse("No service between Wembley Park/Uxbridge/Watford/Chesham/Amersham while emergency services deal "
                  "with a casualty on the track. GOOD SERVICE on the rest of the line.", "Part Suspended")
        self.assertEqual(set(p.sections), set(ALL_SECTIONS) - {"city", "inner_trunk"})

    def test_junction_station_alone_is_partial(self):
        p = parse("Minor delays at Harrow-on-the-Hill due to a faulty train. GOOD SERVICE on the rest of the line.")
        self.assertEqual(p.status, "partial")
        self.assertEqual(set(p.sections), {"outer_trunk", "uxbridge", "north_trunk"})


class TextQuirkTests(unittest.TestCase):
    def test_spelling_variants(self):
        cases = {
            "Severe delays between Harrow-on-the-Hill to to Aldgate due to an earlier trespasser on the track.":
                {"city", "inner_trunk", "outer_trunk"},
            "No service between Baker Str. and Aldgate while we fix a faulty train.": {"city"},
            "Severe delays Aldgate and Baker Street while we fix a signal system failure.": {"city"},
            "No service between Baker Street and Aldgate East while we fix a faulty train at King's Cross.": {"city"},
        }
        for text, sections in cases.items():
            with self.subTest(text=text):
                p = parse(text)
                self.assertEqual(p.status, "full")
                self.assertEqual(set(p.sections), sections)

    def test_tfl_typos_for_severity(self):
        p = parse("No severe between Harrow-on-the-Hill and Amersham/Chesham/Watford while we respond to a fire "
                  "alert at Northwood.", "Part Suspended")
        self.assertEqual(set(p.sections.values()), {"no_service"})
        self.assertEqual(parse("Minor delay due to an earlier person ill on a train.").worst, "minor")

    def test_other_railways_and_travel_advice_are_ignored(self):
        p = parse("No service between Harrow-on-the-Hill and Aldgate while we respond to a fire at Neasden. SEVERE "
                  "DELAYS on the rest of the line.\r\nChiltern railway services are running between Amersham and "
                  "Aylesbury.\r\nTickets will be accepted on London Buses.", "Severe Delays")
        self.assertEqual(p.sections["amersham"], "severe")
        self.assertEqual(p.cause_stations, ["Neasden"])

    def test_next_southbound_train_is_advice_not_direction_or_cause(self):
        p = parse("Minor delays between Moor Park and Chesham due to train cancellations. After the 07:03 departure "
                  "from Chesham, the next southbound train will be at 08:07. GOOD SERVICE on the rest of the line.")
        self.assertEqual(p.directions, set())
        self.assertEqual(p.cause_stations, [])
        self.assertEqual(set(p.sections), {"amersham", "chesham"})

    def test_outlook_sentence_does_not_add_whole_line_closure(self):
        p = parse("No service between Harrow-on-the-Hill and Aldgate and SEVERE DELAYS on the rest of the line while "
                  "emergency services respond to a large fire near the railway at Neasden. Service is not expected "
                  "to resume fully until early afternoon on Saturday, 29 August.", "Severe Delays")
        self.assertEqual(p.sections["uxbridge"], "severe")
        self.assertEqual(p.status, "full")


class LocationRuleTests(unittest.TestCase):
    def test_cause_station_is_not_an_affected_section(self):
        p = parse("Severe delays due to an earlier track fault at Neasden.", "Severe Delays")
        self.assertEqual(p.status, "unspecified")
        self.assertEqual(p.sections, {})
        self.assertEqual(p.unspecified, "severe")
        self.assertEqual(p.cause_stations, ["Neasden"])

    def test_unlocated_no_service_is_whole_line_only_when_stored_as_suspended(self):
        text = "No service while we respond to a fire alert at Neasden."
        self.assertEqual(set(parse(text, "Suspended").sections), set(ALL_SECTIONS))
        self.assertEqual(parse(text, "Part Suspended").status, "unspecified")

    def test_direction_only_clause_inherits_previous_stretch(self):
        p = parse("Severe delays between Watford and Harrow-on-the-Hill southbound only and MINOR DELAYS northbound "
                  "due to a signal failure at Northwood.", "Severe Delays")
        self.assertEqual(footprint(p), (("north_trunk", "northbound", "minor"), ("north_trunk", "southbound", "severe"),
                                        ("watford", "northbound", "minor"), ("watford", "southbound", "severe")))

    def test_rest_of_line_covers_the_other_direction_of_a_one_way_stretch(self):
        p = parse("No service between Baker Street and Harrow-on-the-Hill northbound only while we fix a signal "
                  "failure at Neasden. SEVERE delays on the rest of the line.", "Severe Delays")
        fp = footprint(p)
        self.assertIn(("inner_trunk", "northbound", "no_service"), fp)
        self.assertIn(("inner_trunk", "both", "severe"), fp)
        self.assertEqual(p.sections["inner_trunk"], "no_service")

    def test_mixed_located_and_unlocated_is_partial(self):
        p = parse("Severe delays due to train cancellations and SEVERE DELAYS between Moor Park and Chesham due to "
                  "an earlier faulty train.", "Severe Delays")
        self.assertEqual(p.status, "partial")
        self.assertEqual(p.unspecified, "severe")

    def test_text_can_reach_a_worse_tier_than_the_stored_status(self):
        p = parse("No service between Baker Street and Aldgate and MINOR DELAYS on the rest of the line.")
        self.assertEqual((tier("minor"), tier(p.worst)), ("any", "no_service"))


class GoldSetTests(unittest.TestCase):
    def test_parser_matches_reviewed_reference_set(self):
        with GOLD.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 50)
        for row in rows:
            with self.subTest(id=row["id"]):
                parsed = describe(parse_reason(row["reason"], row["status"]))
                self.assertEqual(read_summary(parsed), read_summary(row["gold"]))

    def test_station_glued_to_next_word(self):
        p = parse("Minor delays between Harrow-on-the-Hill and Aldgateto Baker Street following a late finish of "
                  "engineering work.")
        self.assertEqual(set(p.sections), {"city", "inner_trunk", "outer_trunk"})


class DriftTests(unittest.TestCase):
    def test_severity_changes_are_not_counted_as_section_changes(self):
        frame = pd.DataFrame({
            "slot": [1, 2, 4, 5], "service_date": ["2026-02-10"] * 4,
            "local_time": ["06:30", "06:32", "06:36", "06:38"],
            "status": ["Minor Delays"] * 4, "disrupted": [True] * 4,
            "reason": [
                "Minor delays between Moor Park and Watford.",
                "Severe delays between Moor Park and Watford.",
                "Minor delays between Moor Park and Watford.",
                "Minor delays between Harrow-on-the-Hill and Uxbridge.",
            ],
        })
        result = drift(frame, parse_unique(frame), examples=0)
        self.assertEqual(result["runsWithFootprintChange"], 2)
        self.assertEqual(result["runsWithSectionSetChange"], 1)
        self.assertEqual(result["runsWithLocatedSectionSetChange"], 1)


if __name__ == "__main__":
    unittest.main()
