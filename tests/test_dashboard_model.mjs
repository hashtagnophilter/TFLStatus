import test from "node:test";
import assert from "node:assert/strict";
import {
  aggregate, comparison, csvCell, durationDistribution, freshness, heatmap,
  hourRows, latestCompletedFriday, pairSummary, reasonSummary, selectDaily,
  selectPeriods, toCSV, trend, uniquePeriods, weekDates,
} from "../dashboard/site/assets/model.mjs";

const row = {
  date: "2026-11-23", week: "2026-11-23", line: "a",
  expected: 600, observed: 600, good: 500, disrupted: 80, closed: 10, other: 10,
};
const lines = [{ id: "a", label: "A" }, { id: "b", label: "B" }];
const daily = ["2026-11-16", "2026-11-23"].flatMap(week =>
  weekDates(week).flatMap(date => lines.map(line => ({ ...row, week, date, line: line.id }))),
);
const data = {
  lines, daily, weeks: ["2026-11-16", "2026-11-23"],
  defaultWeek: "2026-11-23", periods: [], pairs: [],
};
const fragments = [
  { id: "one", date: row.date, line: "a", status: "Minor Delays", durationMinutes: 10, reason: "Signal failure" },
  { id: "one", date: row.date, line: "a", status: "Minor Delays", durationMinutes: 20, clippedEnd: true },
  { id: "gap", date: row.date, line: "a", durationMinutes: 90, unknown: true },
];

test("rollups weight observations rather than average rounded percentages", () => {
  const result = aggregate([row, {
    ...row, expected: 20, observed: 10, good: 0, closed: 0, disrupted: 10, other: 0,
  }]);
  assert.equal(result.goodShare, 500 / 600);
  assert.equal(result.coverage, 610 / 620);
});

test("closed-only and unobserved samples have no invented Good Service share", () => {
  assert.equal(aggregate([]).goodShare, null);
  assert.equal(aggregate([{ ...row, observed: 10, good: 0, closed: 10, disrupted: 0, other: 0 }]).goodShare, null);
  const result = aggregate([{ ...row, observed: 500, knownUnknownMinutes: 100 }]);
  assert.equal(result.missing, 100);
  assert.equal(result.observed, 500);
});

test("date selection includes both service dates and a single selected line", () => {
  assert.equal(selectDaily(data, { from: row.date, to: row.date, line: "a" }).length, 1);
});

test("comparable complete weeks allow a change but missing dates suppress it", () => {
  assert.equal(comparison(data, row.week).safe, true);
  assert.equal(comparison(data, row.week).change, 0);
  assert.equal(comparison({ ...data, daily: daily.slice(1) }, row.week).change, null);
});

test("high combined coverage cannot conceal one line below the comparison threshold", () => {
  const changed = daily.map(r => r.line === "a" ? { ...r, observed: 564, good: 464 } : r);
  const result = comparison({ ...data, daily: changed }, row.week);
  assert.ok(result.current.coverage > 0.95);
  assert.equal(result.safe, false);
  assert.equal(result.change, null);
});

test("heatmaps distinguish a measured zero from a missing hour, including the Friday tail", () => {
  const rows = [{
    ...row, date: "2026-11-27",
    hours: [[7, 30, 30, 30, 0, 0, 0], [0, 30, 0, 0, 0, 0, 0]],
  }];
  const friday = heatmap(rows)[4];
  assert.equal(friday.find(cell => cell.hour === 7).disruptedShare, 0);
  assert.equal(friday.find(cell => cell.hour === 0).disruptedShare, null);
  assert.equal(hourRows(rows, "am").length, 1);
});

test("conditional pair shares preserve orientation and use overlapping disruption counts", () => {
  const result = pairSummary([{
    a: "b", b: "a", overlap: 100, aDisrupted: 30, bDisrupted: 20, both: 10,
  }])[0];
  assert.equal(result.a, "a");
  assert.equal(result.simultaneous, 0.1);
  assert.equal(result.givenA, 0.5);
  assert.equal(result.givenB, 1 / 3);
});

test("split fragments count once and sum only their selected durations", () => {
  const result = uniquePeriods(fragments);
  assert.equal(result.length, 1);
  assert.equal(result[0].minutes, 30);
  assert.equal(result[0].estimated, true);
});

test("unknown periods remain inspectable but never imply a cause or severity", () => {
  assert.equal(selectPeriods({ periods: fragments }, { status: "unknown" }).length, 1);
  assert.equal(uniquePeriods(fragments, { unknown: true }).length, 1);
  assert.equal(reasonSummary(fragments)[0].count, 1);
  assert.deepEqual(durationDistribution(fragments).map(bin => bin.count), [0, 0, 1, 0, 0]);
});

test("missing intervening weeks remain visible gaps instead of connecting invented zeroes", () => {
  const result = trend({
    ...data, weeks: ["2026-11-09", "2026-11-23"],
    daily: daily.filter(r => r.week === row.week),
  }, { window: "all" });
  assert.equal(result[1].goodShare, null);
  assert.equal(result[1].complete, false);
});

test("freshness waits for the Friday tail in GMT and BST", () => {
  assert.equal(latestCompletedFriday(new Date("2026-11-28T00:59:59Z")), "2026-11-20");
  assert.equal(latestCompletedFriday(new Date("2026-11-28T01:00:00Z")), "2026-11-27");
  assert.equal(latestCompletedFriday(new Date("2026-07-03T23:59:59Z")), "2026-06-26");
  assert.equal(latestCompletedFriday(new Date("2026-07-04T00:00:00Z")), "2026-07-03");
  assert.equal(freshness({ dataThroughFriday: "2026-11-27" }, new Date("2026-12-05T01:00:00Z")).stale, true);
});

test("summary CSV neutralises formula-like text and preserves real numeric cells", () => {
  for (const value of ["=SUM(A1)", "  +1", "-cmd", "@cmd", "\tformula"]) {
    assert.ok(csvCell(value).startsWith("\"'"));
  }
  assert.equal(csvCell(-3), "-3");
  assert.equal(csvCell(null), "\"\"");
  assert.equal(csvCell("a\"b"), "\"a\"\"b\"");
  assert.ok(toCSV([[1], [2]]).includes("\r\n"));
});
