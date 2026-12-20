import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const template = readFileSync(new URL('../analysis/disruption_scatter_template.html', import.meta.url), 'utf8');
const start = template.indexOf('const durationBins =');
const end = template.indexOf('const draw = () =>', start);
assert.ok(start >= 0 && end > start);
const distribution = {
  children: [],
  replaceChildren() { this.children = []; },
  append(element) { this.children.push(element); },
};
const sandbox = {
  distribution,
  lines: {
    metropolitan: { name: 'Metropolitan', colour: 'purple' },
    bakerloo: { name: 'Bakerloo', colour: 'brown' },
    circle: { name: 'Circle', colour: 'yellow' },
  },
  node: (tag, attrs, text) => ({ tag, attrs, text, append() {} }),
};
vm.runInNewContext(
  `${template.slice(start, end)}\nthis.hooks = { durationBins, durationBin, filterEpisodes, drawDistribution, compositionTotals, compositionPercentages };`,
  sandbox,
);
const { durationBins, durationBin, filterEpisodes, drawDistribution, compositionTotals, compositionPercentages } = sandbox.hooks;

test('duration bands match dashboard boundaries', () => {
  assert.deepEqual(Array.from(durationBins, bin => bin.label),
    ['0–10m', '10–20m', '20–30m', '30–40m', '40–50m', '50–60m', '60–90m', '90–120m', '120m+']);
  const minutes = [0, 9, 10, 19, 20, 29, 30, 39, 40, 49, 50, 59, 60, 89, 90, 119, 120, 1200];
  assert.deepEqual(minutes.map(durationBin), [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8]);
});

test('strike and line filters apply to the distribution using the same episodes', () => {
  const episodes = [
    { line: 'metropolitan', minutes: 10, direct_strike: true },
    { line: 'metropolitan', minutes: 19, direct_strike: false, strike_recovery: true },
    { line: 'metropolitan', minutes: 120, direct_strike: false },
    { line: 'circle', minutes: 20, direct_strike: false },
  ];
  const selected = new Set(['metropolitan', 'circle']);
  const bars = () => distribution.children.filter(element => element.attrs.class === 'bar');
  const counts = line => bars().filter(element => element.attrs['data-line'] === line)
    .map(element => element.attrs['data-count']);

  drawDistribution(filterEpisodes(episodes, selected, false), selected);
  assert.deepEqual(counts('metropolitan'), [0, 2, 0, 0, 0, 0, 0, 0, 1]);
  assert.deepEqual(counts('circle'), [0, 0, 1, 0, 0, 0, 0, 0, 0]);

  drawDistribution(filterEpisodes(episodes, selected, true), selected);
  assert.deepEqual(counts('metropolitan'), [0, 1, 0, 0, 0, 0, 0, 0, 1]);
  assert.equal(counts('circle')[2], 1);

  const onlyCircle = new Set(['circle']);
  drawDistribution(filterEpisodes(episodes, onlyCircle, true), onlyCircle);
  assert.deepEqual(counts('metropolitan'), []);
  assert.equal(counts('circle')[2], 1);
});

test('composition uses disrupted minutes, shared filters and percentages summing to 100', () => {
  const episodes = [
    { line: 'metropolitan', direct_strike: true, composition: { minor_other: 2, severe: 2, no_service: 2 } },
    { line: 'metropolitan', direct_strike: false, composition: { minor_other: 2, severe: 0, no_service: 0 } },
    { line: 'circle', direct_strike: false, composition: { minor_other: 0, severe: 4, no_service: 2 } },
  ];
  const shown = new Set(['metropolitan', 'circle']);
  const all = compositionTotals(filterEpisodes(episodes, shown, false), shown);
  assert.deepEqual(Array.from(all.metropolitan), [4, 2, 2]);
  assert.deepEqual(Array.from(compositionPercentages(all.metropolitan)), [50, 25, 25]);
  const filtered = compositionTotals(filterEpisodes(episodes, shown, true), shown);
  assert.deepEqual(Array.from(filtered.metropolitan), [2, 0, 0]);
  assert.deepEqual(Array.from(compositionPercentages(filtered.circle)), [0, 66.7, 33.3]);
  assert.deepEqual(Array.from(compositionPercentages([1, 1, 1])), [33.4, 33.3, 33.3]);
  assert.equal(compositionPercentages([0, 0, 0]), null);
});
