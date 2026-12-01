/** Pure calculations. Counts are samples, not passengers or train punctuality. */
export const DISRUPTED = ['Minor Delays', 'Severe Delays', 'Part Suspended', 'Planned Closure', 'Suspended', 'Part Closure'];
export const SERVICE_HOURS = [...Array.from({ length: 19 }, (_, i) => i + 5), 0];
export const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
export const ratio = (a, b) => b > 0 ? a / b : null;
export function addDays(date, n) {
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
export function weekday(date) {
  return (new Date(`${date}T12:00:00Z`).getUTCDay() + 6) % 7;
}
export const weekDates = week => Array.from({ length: 5 }, (_, i) => addDays(week, i));
export function aggregate(rows) {
  const out = { expected: 0, observed: 0, good: 0, disrupted: 0, closed: 0, other: 0, knownUnknownMinutes: 0 };
  for (const row of rows) for (const key of Object.keys(out)) out[key] += Number(row[key]) || 0;
  out.missing = Math.max(0, out.expected - out.observed);
  out.coverage = ratio(out.observed, out.expected);
  out.goodShare = ratio(out.good, out.observed - out.closed);
  out.disruptedShare = ratio(out.disrupted, out.observed - out.closed);
  return out;
}
export function selectDaily(data, { from, to, week, line = 'all' } = {}) {
  return data.daily.filter(r => (!from || r.date >= from) && (!to || r.date <= to) &&
    (!week || r.week === week) && (line === 'all' || r.line === line));
}
export function comparison(data, week, line = 'all') {
  const priorWeek = addDays(week, -7);
  const lines = data.lines.filter(l => line === 'all' || l.id === line);
  const currentRows = selectDaily(data, { week, line });
  const priorRows = selectDaily(data, { week: priorWeek, line });
  const current = aggregate(currentRows), previous = aggregate(priorRows);
  const issues = [];
  for (const [label, w, rows] of [['Selected week', week, currentRows], ['Previous week', priorWeek, priorRows]]) {
    const missing = lines.some(l => weekDates(w).some(date => !rows.some(r => r.line === l.id && r.date === date && r.expected > 0)));
    if (missing) issues.push(`${label}: incomplete comparable dates or missing whole lines.`);
    const coverage = aggregate(rows).coverage;
    if (coverage === null || coverage < .95) issues.push(`${label}: coverage below 95% or unavailable.`);
    const lowLines = lines.filter(l => {
      const coverage = aggregate(rows.filter(r => r.line === l.id)).coverage;
      return coverage === null || coverage < .95;
    });
    if (lowLines.length) issues.push(`${label}: line coverage below 95% or unavailable (${lowLines.map(l => l.label).join(', ')}).`);
  }
  const safe = !issues.length && current.goodShare !== null && previous.goodShare !== null;
  return { current, previous, priorWeek, safe, issues, change: safe ? (current.goodShare - previous.goodShare) * 100 : null };
}
export function trend(data, { week = data.defaultWeek, line = 'all', window = '12' } = {}) {
  const available = data.weeks.filter(w => w <= week).sort();
  if (!available.length) return [];
  const start = window === 'all' ? available[0] : [available[0], addDays(week, -77)].sort().at(-1);
  const weeks = [];
  for (let w = start; w <= week; w = addDays(w, 7)) weeks.push(w);
  const lines = data.lines.filter(l => line === 'all' || l.id === line);
  return weeks.map(w => {
    const rows = selectDaily(data, { week: w, line });
    const complete = lines.every(l => weekDates(w).every(date => rows.some(r => r.line === l.id && r.date === date && r.expected > 0)));
    return { week: w, complete, ...aggregate(rows) };
  });
}
export const hourBand = hour => hour >= 7 && hour < 9 ? 'am' : hour >= 17 && hour < 19 ? 'pm' : 'off';
export function hourRows(rows, band = 'all') {
  return rows.flatMap(row => (row.hours || []).filter(h => band === 'all' || hourBand(h[0]) === band)
    .map(h => ({ date: row.date, hour: h[0], expected: h[1], observed: h[2], good: h[3], disrupted: h[4], closed: h[5], other: h[6] })));
}
export function heatmap(rows, band = 'all') {
  const hours = hourRows(rows);
  return Array.from({ length: 5 }, (_, day) => SERVICE_HOURS.map(hour => ({
    day, hour, excluded: band !== 'all' && hourBand(hour) !== band,
    ...aggregate(hours.filter(r => weekday(r.date) === day && r.hour === hour))
  })));
}
export function pairSummary(rows) {
  const groups = new Map();
  for (const r of rows) {
    const key = [r.a, r.b].sort().join('|');
    // Contract supplies a/b directions. Preserve them when canonicalizing.
    const canonical = r.a <= r.b;
    const g = groups.get(key) || { a: canonical ? r.a : r.b, b: canonical ? r.b : r.a, overlap: 0, aDisrupted: 0, bDisrupted: 0, both: 0 };
    g.overlap += r.overlap || 0; g.both += r.both || 0;
    g.aDisrupted += (canonical ? r.aDisrupted : r.bDisrupted) || 0;
    g.bDisrupted += (canonical ? r.bDisrupted : r.aDisrupted) || 0;
    groups.set(key, g);
  }
  return [...groups.values()].map(g => ({ ...g, simultaneous: ratio(g.both, g.overlap),
    givenA: ratio(g.both, g.aDisrupted), givenB: ratio(g.both, g.bDisrupted) }));
}
export function selectPeriods(data, { from, to, line = 'all', status = 'all' } = {}) {
  return data.periods.filter(p => (!from || p.date >= from) && (!to || p.date <= to) &&
    (line === 'all' || p.line === line) && (status === 'all' || (status === 'unknown' ? p.unknown : !p.unknown && p.status === status)));
}
export function reasonCategory(reason) {
  if (!reason || !reason.trim()) return 'No stated reason';
  const groups = [
    ['Signalling', /signal/i], ['Train / rolling stock', /faulty train|defective train|rolling stock|train fault/i],
    ['Track / infrastructure', /track|points|power|infrastructure/i],
    ['Staff availability', /staff|driver|crew/i], ['Customer / safety incident', /customer|passenger|person|police|security|fire alert/i],
    ['Planned works', /engineering|planned work|maintenance/i], ['Weather', /weather|flood|snow|leaves|heat/i]
  ].filter(([, pattern]) => pattern.test(reason));
  return groups.length > 1 ? 'Multiple keyword categories' : groups[0]?.[0] || 'Other stated reason';
}
export function uniquePeriods(fragments, { unknown = false } = {}) {
  const groups = new Map();
  for (const p of fragments.filter(p => Boolean(p.unknown) === unknown)) {
    const g = groups.get(p.id) || { id: p.id, minutes: 0, reason: '', fragments: 0, estimated: false };
    g.minutes += Number(p.durationMinutes) || 0; g.fragments++;
    g.reason ||= p.reason || '';
    g.estimated ||= Boolean(p.startEstimated || p.endEstimated || p.clippedStart || p.clippedEnd);
    groups.set(p.id, g);
  }
  return [...groups.values()];
}
export function reasonSummary(fragments) {
  const groups = new Map();
  for (const p of uniquePeriods(fragments)) {
    const category = reasonCategory(p.reason);
    const g = groups.get(category) || { category, count: 0, minutes: 0 };
    g.count++; g.minutes += p.minutes; groups.set(category, g);
  }
  return [...groups.values()].sort((a, b) => b.count - a.count);
}
export function durationDistribution(fragments) {
  const bins = [{ label: '<15 min', min: 0, max: 15 }, { label: '15–<30', min: 15, max: 30 },
    { label: '30–<60', min: 30, max: 60 }, { label: '60–<120', min: 60, max: 120 },
    { label: '120+ min', min: 120, max: Infinity }];
  const periods = uniquePeriods(fragments);
  return bins.map(b => ({ ...b, count: periods.filter(p => p.minutes >= b.min && p.minutes < b.max).length }));
}
export function latestCompletedFriday(now = new Date()) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23'
  }).formatToParts(now).filter(p => p.type !== 'literal').map(p => [p.type, p.value]));
  const date = `${parts.year}-${parts.month}-${parts.day}`, day = weekday(date);
  const daysBack = day === 5 && Number(parts.hour) < 1 ? 8 : day >= 5 ? day - 4 : day + 3;
  return addDays(date, -daysBack);
}
export function freshness(data, now = new Date()) {
  const expectedFriday = latestCompletedFriday(now);
  return { stale: data.dataThroughFriday < expectedFriday, expectedFriday };
}
export function csvCell(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  let text = value === null || value === undefined ? '' : String(value);
  if (/^\s*[=+\-@]/.test(text) || /^[\t\r\n]/.test(text)) text = `'${text}`;
  return `"${text.replaceAll('"', '""')}"`;
}
export const toCSV = rows => '\uFEFF' + rows.map(row => row.map(csvCell).join(',')).join('\r\n');
export function validateSnapshot(data) {
  if (data?.schemaVersion !== 1 || !['daily', 'periods', 'pairs', 'lines', 'weeks', 'quality'].every(k => Array.isArray(data[k])) ||
    !data.range || !/^\d{4}-\d{2}-\d{2}$/.test(data.defaultWeek || '') ||
    !/^\d{4}-\d{2}-\d{2}$/.test(data.dataThroughFriday || '') ||
    !Number.isFinite(Date.parse(data.generatedAt)) || !Number.isFinite(Date.parse(data.cutoffExclusive))) {
    throw new Error('Unsupported or incomplete snapshot. A schemaVersion 1 build is required.');
  }
  return data;
}
