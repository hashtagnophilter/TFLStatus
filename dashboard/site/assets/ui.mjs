import { aggregate, freshness, toCSV, validateSnapshot } from './model.mjs';
export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const number = value => value === null || value === undefined ? '—' : new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 }).format(value);
export const pct = value => value === null || value === undefined ? 'No data' : `${(value * 100).toFixed(1)}%`;
export const dateLabel = value => value ? new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${value}T12:00:00Z`)) : '—';
export const timeLabel = value => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London', timeZoneName: 'short' }).format(new Date(value));
let promise;
export function loadSnapshot() {
  return promise ||= fetch('./snapshot.json', { cache: 'no-cache' }).then(r => {
    if (!r.ok) throw new Error(`Snapshot request returned HTTP ${r.status}.`);
    return r.json();
  }).then(validateSnapshot);
}
export function lineName(data, id) { return data.lines.find(l => l.id === id)?.label || id; }
export function lineBadge(line) {
  const symbols = { metropolitan: 'M', bakerloo: 'B', circle: 'C', 'hammersmith-city': 'H' };
  // Established palette: never interpolate arbitrary data into CSS.
  return `<span class="line-badge line-${esc(line.id)}"><span class="line-symbol" aria-hidden="true">${symbols[line.id] || '•'}</span>${esc(line.label)}</span>`;
}
export function lineOptions(data, all = true) {
  return (all ? '<option value="all">All four lines</option>' : '') + data.lines.map(l => `<option value="${esc(l.id)}">${esc(l.label)}</option>`).join('');
}
export function weekOptions(data) {
  return [...data.weeks].reverse().map(w => `<option value="${esc(w)}">Week of ${dateLabel(w)}</option>`).join('');
}
export function table(headers, rows, caption = '') {
  return `<div class="table-scroll" tabindex="0" role="region" aria-label="${esc(caption || 'Data table')}"><table>${caption ? `<caption>${esc(caption)}</caption>` : ''}<thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.length ? rows.map(row => `<tr>${row.map((v, i) => i === 0 ? `<th scope="row">${v}</th>` : `<td>${v}</td>`).join('')}</tr>`).join('') : `<tr><td colspan="${headers.length}">No matching observations.</td></tr>`}</tbody></table></div>`;
}
export function numericDetails(headers, rows, caption) {
  return `<details class="numeric"><summary>Read the numbers · ${esc(caption)}</summary>${table(headers, rows, caption)}</details>`;
}
export function stat(label, value, note = '') {
  return `<div class="stat"><dt>${esc(label)}</dt><dd>${value}<p>${esc(note)}</p></dd></div>`;
}
export function bars(rows, { label = 'label', value = 'count', unit = 'periods', percent = false } = {}) {
  if (!rows.length) return '<p class="empty">No supported records in this selection.</p>';
  const max = percent ? 1 : Math.max(1, ...rows.map(r => r[value] || 0));
  return `<div class="bar-list">${rows.map(r => `<div class="bar-row"><span>${esc(r[label])}</span><div class="bar-track" aria-hidden="true"><i style="width:${Math.max(0, (r[value] || 0) / max * 100)}%"></i></div><strong>${percent ? pct(r[value]) : `${number(r[value])} ${esc(unit)}`}</strong></div>`).join('')}</div>`;
}
let chartId = 0;
export function trendChart(points, title = 'Good Service share by service week') {
  if (!points.length) return '<p class="empty">No weeks available for this window.</p>';
  const id = `trend-${++chartId}`;
  const x = i => 48 + i * (820 / Math.max(1, points.length - 1));
  const y = v => 208 - v * 170;
  let path = '', connected = false;
  for (const [i, p] of points.entries()) {
    if (p.goodShare === null) { connected = false; continue; }
    path += `${connected ? 'L' : 'M'}${x(i)},${y(p.goodShare)} `; connected = true;
  }
  return `<div class="chart-frame"><svg viewBox="0 0 920 255" role="img" aria-labelledby="${id}-title ${id}-desc">
    <title id="${id}-title">${esc(title)}</title><desc id="${id}-desc">Weekly sampled Good Service shares, zero to 100 percent. Gaps are missing observations. Open the numeric table for coverage and exact values.</desc>
    ${[0, .5, 1].map(t => `<line x1="48" x2="880" y1="${y(t)}" y2="${y(t)}" class="gridline"/><text x="38" y="${y(t) + 4}" text-anchor="end">${t * 100}%</text>`).join('')}
    <path d="${path}" class="trend-path"/>
    ${points.map((p, i) => p.goodShare === null ? '' : `<circle cx="${x(i)}" cy="${y(p.goodShare)}" r="${p.coverage < .95 || p.complete === false ? 4.5 : 3}" class="${p.coverage < .95 || p.complete === false ? 'low-coverage' : 'trend-dot'}"><title>${esc(p.week)}: ${pct(p.goodShare)}, coverage ${pct(p.coverage)}, ${p.complete === false ? 'incomplete line-dates' : 'all line-dates present'}</title></circle>`).join('')}
    <text x="48" y="240">${esc(dateLabel(points[0].week))}</text><text x="880" y="240" text-anchor="end">${esc(dateLabel(points.at(-1).week))}</text>
  </svg></div><p class="chart-note">Fixed 0–100% scale. Hollow points flag coverage below 95% or incomplete line-dates; missing weeks break the line. Aggregate shares can change when line coverage changes.</p>
  ${numericDetails(['Week of', 'Good Service share', 'Coverage', 'Observed', 'Expected', 'Line-date completeness'], points.map(p => [esc(p.week), pct(p.goodShare), pct(p.coverage), number(p.observed), number(p.expected), p.complete === false ? 'Incomplete' : 'All expected line-dates present']), 'weekly trend')}`;
}
export function downloadSummary(data, rows, filename) {
  const summary = data.lines.map(l => {
    const a = aggregate(rows.filter(r => r.line === l.id));
    return [l.label, a.expected, a.observed, a.missing, a.good, a.disrupted, a.closed, a.other, a.goodShare, a.coverage];
  });
  const csv = toCSV([['Line', 'Expected samples', 'Observed samples', 'Missing samples', 'Good samples', 'Disrupted samples', 'Closed samples', 'Other samples', 'Good share (0–1; observed minus closed)', 'Coverage (0–1)'], ...summary]);
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function mountShell(page) {
  const names = [['index', 'Overview'], ['weekly', 'The weekly'], ['pulse', 'Network pulse'], ['explorer', 'Archive explorer']];
  $('#site-header').innerHTML = `<a class="brand" href="./index.html" aria-label="Four lines, overview"><span class="brand-mark" aria-hidden="true">4</span><span>FOUR LINES<span class="brand-sub">An independent TfL status archive</span></span></a>
    <nav aria-label="Dashboard concepts">${names.map(([id, name]) => `<a href="./${id}.html" ${id === page ? 'aria-current="page"' : ''}>${name}</a>`).join('')}</nav>`;
  $('#site-footer').innerHTML = `<div><strong>A small archive. A transparent system.</strong><p>TfL → Azure Functions → Table Storage → static weekly report.</p><p>An independent data-exploration project, built with AI-assisted development. Not an official TfL product.</p></div><a href="https://github.com/hashtagnophilter/TFLStatus">Explore the source on GitHub ↗</a>`;
}
export function renderMetadata(data) {
  const f = freshness(data);
  $('#build-state').className = `build-state ${f.stale ? 'stale' : 'ready'}`;
  $('#build-state').innerHTML = `<span class="state-dot" aria-hidden="true"></span><strong>${f.stale ? 'Archive behind latest completed week' : 'Snapshot loaded'}</strong>
    <span>Through Fri ${dateLabel(data.dataThroughFriday)} · built ${esc(timeLabel(data.generatedAt))} · not live</span>`;
  $('#methodology').innerHTML = `<details><summary>Methodology, coverage & project notes</summary><div class="method-grid">
    <section><h3>What is measured?</h3><p>Sampled line-status observations for Metropolitan, Bakerloo, Circle and Hammersmith & City. Good Service share = good ÷ (observed − closed). Disrupted includes Minor/Severe Delays, Part Suspended, Planned Closure, Suspended and Part Closure. Other statuses remain separate. These are not passenger or train punctuality metrics.</p>
    <p>Rollups sum raw counts, never average percentages. Coverage = observed ÷ expected. Missing = expected − observed; known-unknown minutes overlap missing data and are not extra observations. A full service day expects 600 samples per line.</p></section>
    <section><h3>Time & completeness</h3><p>Dates are London service dates, 05:00–01:00 next morning. Weekly reports cover Monday–Friday; Friday includes the Saturday 01:00 tail. AM 07:00–&lt;09:00; PM 17:00–&lt;19:00; off-peak is all remaining monitored hours.</p><p>Snapshot cutoff (exclusive): ${esc(timeLabel(data.cutoffExclusive))}. Available service dates: ${dateLabel(data.range.from)}–${dateLabel(data.range.to)}. ${f.stale ? `The latest completed London service week ends ${dateLabel(f.expectedFriday)}; this archive has not reached it.` : `Freshness checked against the latest completed London service week, ending ${dateLabel(f.expectedFriday)}.`}</p></section>
    <section><h3>Recorded periods ≠ exact incidents</h3><p>Period counts use unique IDs; durations sum selected service-day fragments. Estimates, clipped boundaries and backfilled records are labelled. Unknown disruption periods are separate from observed percentages and excluded from status/reason inference. Keyword reason groups are heuristic, not official root causes.</p><p>Simultaneous disruption describes co-occurrence, not causation. No successive periods are linked as an escalation. Incomplete coverage can hide disruptions; previous-week changes are withheld below 95% coverage or without comparable dates and lines.</p></section>
    <section><h3>Build & provenance</h3><p>One same-origin snapshot download per page. No browser calls to Azure or TfL, no auto-refresh, no raw archive publication. Azure Functions collect TfL data into Table Storage; a build creates this static weekly report. UI exploration uses vanilla JavaScript and SVG, with AI-assisted development.</p>
    <ul>${data.lines.map(l => `<li>${esc(l.label)}: archive begins ${dateLabel(l.firstServiceDate)}</li>`).join('')}</ul>
    ${data.quality.length ? `<h4>Source quality notes</h4><ul>${data.quality.map(q => `<li><strong>${esc(q.title)}</strong> ${esc(q.detail)} <small>(${esc(q.code)})</small></li>`).join('')}</ul>` : '<p>No additional quality notes supplied by this build; this is not proof of complete coverage.</p>'}
    <p>Design references: <a href="https://d3js.org/d3-scale-chromatic">colour-scale guidance</a>; <a href="https://datavizproject.com/data-type/heat-map/">matrix heatmap encoding</a>. A table is provided wherever precise chart comparison matters.</p></section>
    </div></details>`;
}
export function showError(error) {
  $('#build-state').className = 'build-state error';
  $('#build-state').textContent = 'Snapshot unavailable · no results displayed';
  $('#app').innerHTML = `<section class="error-panel"><p class="eyebrow">Build / load issue</p><h2>The archive could not be loaded.</h2><p>${esc(error.message)}</p><p>This page needs a schemaVersion 1 <code>snapshot.json</code> beside the HTML, served over HTTP(S). No example values have been substituted. Check the static build and reload the page.</p><button type="button" id="reload">Reload page</button></section>`;
  $('#reload').addEventListener('click', () => location.reload());
}
