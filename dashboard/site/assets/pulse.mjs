import { aggregate, addDays, selectDaily, trend, hourRows, heatmap, pairSummary, WEEKDAYS, comparison } from './model.mjs';
import { $, $$, esc, pct, number, dateLabel, loadSnapshot, mountShell, renderMetadata, showError, weekOptions, lineOptions, lineName, lineBadge, stat, table, trendChart, bars, downloadSummary } from './ui.mjs';
mountShell('pulse');
try {
  const data = await loadSnapshot();
  renderMetadata(data);
  const params = new URLSearchParams(location.search);
  const state = { week: data.weeks.includes(params.get('week')) ? params.get('week') : data.defaultWeek,
    line: data.lines.some(l => l.id === params.get('line')) ? params.get('line') : 'all', window: '12', band: 'all' };
  let selectedRows = [];
  $('#app').innerHTML = `<div class="control-panel"><div class="controls">
    <label>Window ending<select id="week">${weekOptions(data)}</select></label><label>History window<select id="window"><option value="12">12 service weeks</option><option value="all">All history to this week</option></select></label>
    <label>Focus line<select id="line">${lineOptions(data)}</select></label><fieldset class="band-switch"><legend>Hourly analysis window</legend>
    ${[['all', 'Full day'], ['am', 'AM 07–09'], ['pm', 'PM 17–19'], ['off', 'Off-peak']].map(([value, name]) => `<label><input type="radio" name="band" value="${value}" ${value === 'all' ? 'checked' : ''}>${name}</label>`).join('')}</fieldset>
    </div><p class="status-note">AM includes 07:00 and 08:00; PM includes 17:00 and 18:00. Off-peak = all other monitored hours. Trends and pairs always use full days.</p></div>
    <p id="selection-state" class="status-note" role="status"></p><div id="analysis"></div>`;
  $('#week').value = state.week; $('#line').value = state.line;
  function render() {
    const points = trend(data, state), from = points[0]?.week || state.week, to = addDays(state.week, 4);
    selectedRows = selectDaily(data, { from, to, line: state.line });
    const a = aggregate(hourRows(selectedRows, state.band)), full = aggregate(selectedRows);
    const cells = heatmap(selectedRows, state.band);
    const poorWeeks = points.filter(p => p.coverage === null || p.coverage < .95).length;
    const incompleteWeeks = points.filter(p => comparison(data, p.week, state.line).issues.some(i => i.startsWith('Selected week:'))).length;
    const bands = [['am', 'AM · 07:00–09:00'], ['pm', 'PM · 17:00–19:00'], ['off', 'Off-peak · remaining hours']].map(([id, label]) => ({ label, ...aggregate(hourRows(selectedRows, id)) }));
    const pairs = pairSummary(data.pairs.filter(p => p.date >= from && p.date <= to && (state.line === 'all' || p.a === state.line || p.b === state.line)));
    $('#selection-state').textContent = `${dateLabel(from)}–${dateLabel(to)} · ${state.line === 'all' ? 'all four lines' : lineName(data, state.line)} · ${points.length} service weeks.`;
    $('#analysis').innerHTML = `${poorWeeks || incompleteWeeks ? `<div class="notice"><strong>Coverage limits pattern comparison.</strong> ${poorWeeks} week(s) below 95% coverage or without observations; ${incompleteWeeks} week(s) have missing comparable dates/lines or low coverage. Trends are descriptive only. Early line starts and missing data can change the observed mix.</div>` : ''}
      <dl class="stats" style="margin-top:1.5rem">${stat('Hourly window · Good Service', pct(a.goodShare), 'Observed samples excluding closed')}${stat('Hourly window · disrupted', pct(a.disruptedShare), 'Disrupted ÷ (observed − closed)')}${stat('Hourly window · coverage', pct(a.coverage), `${number(a.observed)} / ${number(a.expected)} hourly samples`)}${stat('Full-day missing', number(full.missing), 'Supplied daily rows only; not added to observed')}</dl>
      <section class="section"><div class="section-head"><div><p class="eyebrow">Signal 01 / Temporal matrix</p><h2>When did disruption show up?</h2></div><p>Disrupted share of eligible samples, aggregated by London weekday and hour. Select any cell for its counts. 00 is the next morning of that service day.</p></div>
      <div class="table-scroll" tabindex="0" role="region" aria-label="Hour by weekday disruption matrix; scroll horizontally on small screens"><table class="heatmap"><caption>Each cell is disrupted ÷ (observed − closed). Counts and coverage are available by selecting a cell; zero and no data are different.</caption><thead><tr><th scope="col">Day</th>${cells[0].map(c => `<th scope="col">${String(c.hour).padStart(2, '0')}${c.hour === 0 ? '⁺' : ''}</th>`).join('')}</tr></thead><tbody>${cells.map((row, day) => `<tr><th scope="row">${WEEKDAYS[day]}</th>${row.map((c, i) => `<td>${c.excluded ? '<span class="excluded" aria-label="Outside selected hourly window">—</span>' :
        `<button type="button" class="${c.disruptedShare === null ? 'no-data' : ''}" data-cell="${day}-${i}" data-level="${c.disruptedShare === null || c.disruptedShare === 0 ? 0 : c.disruptedShare < .05 ? 1 : c.disruptedShare < .15 ? 2 : c.disruptedShare < .3 ? 3 : 4}" aria-pressed="false" aria-label="${WEEKDAYS[day]} ${String(c.hour).padStart(2, '0')}:00${c.hour === 0 ? ' following morning' : ''}, disruption ${pct(c.disruptedShare)}, coverage ${pct(c.coverage)}">${c.disruptedShare === null ? 'N/D' : c.disruptedShare > 0 && c.disruptedShare < .01 ? '&lt;1%' : (c.disruptedShare * 100).toFixed(0) + '%'}</button>`}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <div class="heat-legend"><span>Colour bands: 0 · &gt;0–&lt;5 · 5–&lt;15 · 15–&lt;30 · 30–100%</span><span>Whole % labels; &lt;1% retains small nonzero values</span><span>0% = zero disrupted samples</span><span>N/D = no eligible data</span><span>— = outside hourly window</span><span>⁺ = next morning</span></div>
      <div class="cell-detail" id="cell-detail" role="status">Select a cell with a pointer, Tab + Enter, or the arrow keys to inspect its exact counts. No colour interpretation is required.</div></section>
      <section class="section"><div class="section-head"><div><p class="eyebrow">Signal 02 / Commute windows</p><h2>Same denominator. Different hours.</h2></div><p>All three windows shown, independent of the hourly selection above. No passenger weighting or significance test is implied.</p></div>
      ${bars(bands, { value: 'disruptedShare', percent: true })}<p class="chart-note">Disrupted share on a fixed 0–100% bar scale. Compare coverage before comparing service.</p>
      ${table(['Window', 'Disrupted share', 'Good share', 'Coverage', 'Observed', 'Eligible (excl. closed)'], bands.map(b => [esc(b.label), pct(b.disruptedShare), pct(b.goodShare), pct(b.coverage), number(b.observed), number(b.observed - b.closed)]), 'Hourly-window counts and denominators')}</section>
      <section class="section"><div class="section-head"><div><p class="eyebrow">Signal 03 / Weekly trace</p><h2>Step back to the full day.</h2></div><a class="section-link" href="./weekly.html?week=${esc(state.week)}">Read this week’s editorial →</a></div>${trendChart(points)}</section>
      <section class="section"><div class="section-head"><div><p class="eyebrow">Signal 04 / Co-occurrence</p><h2>Together is not because.</h2></div><p>Daily pair data, aggregated over this date window. The hour filter does not apply: hourly pair observations are not supplied.</p></div>
      <p class="small muted">“Both / overlap” is the share of valid overlapping observations with both lines disrupted. Conditional shares use each line’s disrupted observations <em>within that overlap only</em>. The result is not a correlation coefficient, network cascade or causal explanation. Small or incomplete overlap can mislead.</p>
      ${table(['Line pair (A / B)', 'Both / overlap', 'Both disrupted', 'Overlap samples', 'B disrupted given A', 'A disrupted given B', 'A / B disrupted in overlap'], pairs.map(p => [
        `<span class="pair-name">${lineBadge(data.lines.find(l => l.id === p.a) || { id: p.a, label: p.a })}<span>/</span>${lineBadge(data.lines.find(l => l.id === p.b) || { id: p.b, label: p.b })}</span>`,
        pct(p.simultaneous), number(p.both), number(p.overlap), pct(p.givenA), pct(p.givenB), `${number(p.aDisrupted)} / ${number(p.bDisrupted)}`
      ]), 'Full-day simultaneous disruption — valid overlapping samples only')}
      <p class="chart-note">A dash or “No data” is not zero. Unknown periods are not added to pairwise observed counts.</p></section>
      <div class="controls"><button type="button" id="export">Download full-day window summary CSV ↓</button><a class="section-link" href="./explorer.html?week=${esc(state.week)}${state.line === 'all' ? '' : '&line=' + esc(state.line)}">Investigate individual service days →</a></div>`;
    $$('[data-cell]').forEach(button => {
      button.addEventListener('click', () => {
        $$('[data-cell]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
        const [day, i] = button.dataset.cell.split('-').map(Number), c = cells[day][i];
        $('#cell-detail').innerHTML = `<strong>${WEEKDAYS[day]} · ${String(c.hour).padStart(2, '0')}:00–${String((c.hour + 1) % 24).padStart(2, '0')}:00${c.hour === 0 ? ' next morning' : ''} London</strong><br>
          Disrupted ${pct(c.disruptedShare)} (${number(c.disrupted)} / ${number(c.observed - c.closed)} eligible samples) · Good ${number(c.good)} · Closed ${number(c.closed)} · Other ${number(c.other)} · Coverage ${pct(c.coverage)} (${number(c.observed)} / ${number(c.expected)}) · Missing ${number(c.missing)}.`;
      });
      button.addEventListener('keydown', e => {
        const [day, i] = button.dataset.cell.split('-').map(Number);
        const next = e.key === 'ArrowRight' ? [day, i + 1] : e.key === 'ArrowLeft' ? [day, i - 1] : e.key === 'ArrowDown' ? [day + 1, i] : e.key === 'ArrowUp' ? [day - 1, i] : null;
        if (next) { e.preventDefault(); $(`[data-cell="${next.join('-')}"]`)?.focus(); }
      });
    });
    $('#export').addEventListener('click', () => downloadSummary(data, selectedRows, `four-lines-${from}-${to}.csv`));
  }
  for (const key of ['week', 'window', 'line']) $(`#${key}`).addEventListener('change', e => { state[key] = e.target.value; render(); });
  $$('[name="band"]').forEach(radio => radio.addEventListener('change', e => { state.band = e.target.value; render(); }));
  render();
} catch (error) { showError(error); }
