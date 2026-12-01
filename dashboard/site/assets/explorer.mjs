import { aggregate, addDays, weekday, selectDaily, selectPeriods, uniquePeriods, reasonSummary, durationDistribution, DISRUPTED } from './model.mjs';
import { $, $$, esc, pct, number, dateLabel, timeLabel, loadSnapshot, mountShell, renderMetadata, showError, lineOptions, lineName, lineBadge, table, bars, stat, downloadSummary } from './ui.mjs';
mountShell('explorer');
try {
  const data = await loadSnapshot();
  renderMetadata(data);
  const params = new URLSearchParams(location.search);
  const week = data.weeks.includes(params.get('week')) ? params.get('week') : data.defaultWeek;
  const state = { from: week < data.range.from ? data.range.from : week,
    to: addDays(week, 4) > data.range.to ? data.range.to : addDays(week, 4),
    line: data.lines.some(l => l.id === params.get('line')) ? params.get('line') : 'all',
    status: 'all', date: week, month: week.slice(0, 7), page: 0 };
  state.date = state.from; state.month = state.from.slice(0, 7);
  let currentRows = [], currentPeriods = [];
  const statuses = [...new Set([...DISRUPTED, ...data.periods.filter(p => !p.unknown).map(p => p.status)])].sort();
  $('#app').innerHTML = `<form id="filters" class="control-panel"><div class="controls">
    <label>Line<select id="line">${lineOptions(data)}</select></label>
    <label>Period status<select id="status"><option value="all">All recorded periods</option>${statuses.map(s => `<option value="${esc(s)}">${esc(s)}</option>`).join('')}<option value="unknown">Unknown periods only</option></select></label>
    <label>From service date<input type="date" id="from" required min="${esc(data.range.from)}" max="${esc(data.range.to)}"></label>
    <label>To service date<input type="date" id="to" required min="${esc(data.range.from)}" max="${esc(data.range.to)}"></label>
    <button class="primary" type="submit">Apply dates</button><button type="button" id="all-history">All history</button>
    </div><p class="status-note">Date controls set the analysis range; choose a day below for the timeline. Status filters affect periods only—not sampled status shares or calendar markers.</p>
    <p id="filter-error" class="status-note" role="alert"></p></form>
    <p id="selection-state" class="status-note" role="status"></p>
    <div class="archive-layout"><aside class="calendar-panel" aria-label="Choose a service day"><div id="calendar"></div>
      <div class="calendar-legend"><span>○ Observed, no sampled disruption</span><span>! Sampled disruption / known period</span><span>— No samples · ? explicit unknown gap</span></div>
      <p class="small muted">Markers are not completeness ratings. Partial days can look quiet because data is missing. All statuses shown on calendar.</p>
      <button type="button" id="return-week">Reset to report week</button></aside>
      <section id="day-detail" aria-label="Selected service-day detail"></section></div>
    <section class="section" id="range-analysis" aria-label="Selected-range analysis"></section>`;
  $('#line').value = state.line; $('#from').value = state.from; $('#to').value = state.to;
  function applyDates(from, to) {
    if (!from || !to || from > to || from < data.range.from || to > data.range.to) {
      $('#filter-error').textContent = `Choose an ordered range between ${data.range.from} and ${data.range.to}.`;
      return;
    }
    $('#filter-error').textContent = '';
    state.from = from; state.to = to;
    if (state.date < from || state.date > to) state.date = from;
    state.month = state.date.slice(0, 7); state.page = 0;
    $('#from').value = from; $('#to').value = to;
    render();
  }
  function renderCalendar() {
    const first = `${state.month}-01`, start = addDays(first, -weekday(first));
    const nextMonth = addDays(`${state.month}-28`, 4).slice(0, 7);
    const end = addDays(`${nextMonth}-01`, -1);
    const weeks = Math.ceil((weekday(first) + Number(end.slice(-2))) / 7);
    const monthLabel = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${first}T12:00:00Z`));
    const monthRows = [];
    for (let w = 0; w < weeks; w++) {
      const cells = [];
      for (let d = 0; d < 7; d++) {
        const date = addDays(start, w * 7 + d);
        if (!date.startsWith(state.month)) { cells.push('<td></td>'); continue; }
        const rows = selectDaily(data, { from: date, to: date, line: state.line }), a = aggregate(rows);
        const periods = selectPeriods(data, { from: date, to: date, line: state.line });
        const unknown = periods.some(p => p.unknown);
        const hasDisruption = a.disrupted > 0 || periods.some(p => !p.unknown);
        const type = !a.observed ? 'no-data' : hasDisruption ? 'disruption' : 'clear-day';
        const marker = unknown ? '?' : !a.observed ? '—' : hasDisruption ? '!' : '○';
        const desc = `${dateLabel(date)}: ${!a.observed ? 'no observed samples' : hasDisruption ? 'disruption recorded' : 'no sampled disruption'}, coverage ${pct(a.coverage)}${unknown ? ', explicit unknown period present' : ''}`;
        cells.push(`<td><button type="button" data-date="${date}" class="${type}" aria-label="${esc(desc)}" aria-pressed="${date === state.date}" ${date < state.from || date > state.to ? 'disabled' : ''}>${Number(date.slice(-2))}<span aria-hidden="true">${marker}</span></button></td>`);
      }
      monthRows.push(`<tr>${cells.join('')}</tr>`);
    }
    $('#calendar').innerHTML = `<div class="calendar-nav"><button type="button" id="prev-month" aria-label="Previous month" ${state.month <= state.from.slice(0, 7) ? 'disabled' : ''}>←</button><h3 id="calendar-title">${monthLabel}</h3><button type="button" id="next-month" aria-label="Next month" ${state.month >= state.to.slice(0, 7) ? 'disabled' : ''}>→</button></div>
      <table class="calendar" aria-labelledby="calendar-title"><thead><tr>${['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((l, i) => `<th scope="col" aria-label="${['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i]}">${l}</th>`).join('')}</tr></thead><tbody>${monthRows.join('')}</tbody></table>
      <p class="chart-note">Service dates in this month. Days outside the selected range are disabled.</p>`;
    $$('[data-date]').forEach(button => {
      button.addEventListener('click', () => {
        state.date = button.dataset.date; state.page = 0;
        // Keep the active calendar button mounted so keyboard focus is retained.
        $$('[data-date]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
        renderDay();
      });
      button.addEventListener('keydown', e => {
        const offset = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 7, ArrowUp: -7 }[e.key];
        if (offset) {
          e.preventDefault();
          const date = addDays(button.dataset.date, offset);
          if (date < state.from || date > state.to) return;
          if (date.slice(0, 7) !== state.month) { state.month = date.slice(0, 7); renderCalendar(); }
          $(`[data-date="${date}"]`)?.focus();
        }
      });
    });
    const changeMonth = delta => {
      state.month = delta > 0 ? nextMonth : addDays(first, -1).slice(0, 7);
      renderCalendar();
      $(`#${delta > 0 ? 'next' : 'prev'}-month`)?.focus();
    };
    $('#prev-month').addEventListener('click', () => changeMonth(-1));
    $('#next-month').addEventListener('click', () => changeMonth(1));
  }
  function renderDay() {
    const rows = currentRows.filter(r => r.date === state.date), a = aggregate(rows);
    const fragments = currentPeriods.filter(p => p.date === state.date).sort((a, b) => a.start.localeCompare(b.start) || a.line.localeCompare(b.line));
    const known = uniquePeriods(fragments), unknown = uniquePeriods(fragments, { unknown: true });
    const pageSize = 25, pages = Math.ceil(fragments.length / pageSize);
    state.page = Math.min(state.page, Math.max(0, pages - 1));
    const shown = fragments.slice(state.page * pageSize, (state.page + 1) * pageSize);
    const expectedLines = data.lines.filter(l => state.line === 'all' || l.id === state.line);
    const missingLines = expectedLines.filter(l => !rows.some(r => r.line === l.id));
    $('#day-detail').innerHTML = `<div class="day-summary"><p class="eyebrow">Service-day notebook / 05:00–01:00 London</p><h2>${dateLabel(state.date)}</h2>
      <div class="mini-stats"><span><strong>${pct(a.goodShare)}</strong>Good Service share</span><span><strong>${pct(a.coverage)}</strong>coverage</span><span><strong>${known.length} + ${unknown.length} unknown</strong>matching unique period IDs</span></div></div>
      ${a.observed === 0 ? '<div class="notice"><strong>No observed samples for this day and line selection.</strong> This does not mean zero disruption. Explicit unknown periods, if present, remain listed below.</div>' :
        a.coverage < .95 ? `<div class="notice"><strong>Partial coverage: ${pct(a.coverage)}.</strong> Recorded periods and sampled shares are incomplete, not the full service-day experience.</div>` : ''}
      ${missingLines.length ? `<p class="small muted">No daily rows for: ${missingLines.map(l => esc(l.label)).join(', ')}. These are not treated as zero-disruption lines.</p>` : ''}
      <p class="small muted">${number(a.disrupted)} disrupted samples · ${number(a.missing)} missing samples in supplied rows · ${number(a.closed)} closed · ${number(a.other)} other. Status filter: ${esc(state.status === 'all' ? 'all recorded periods' : state.status)}. ${fragments.length} matching fragment(s).</p>
      ${table(['Line', 'Good Service', 'Coverage', 'Observed / expected', 'Disrupted samples'], rows.map(r => { const s = aggregate([r]); return [lineBadge(data.lines.find(l => l.id === r.line) || { id: r.line, label: r.line }), pct(s.goodShare), pct(s.coverage), `${number(s.observed)} / ${number(s.expected)}`, number(s.disrupted)]; }), 'Day-level sampled status; unaffected by period-status filter')}
      <h3 style="margin-top:1.7rem">Recorded periods, in timestamp order</h3>
      <p class="chart-note">List order is not a continuous incident chain. There are no implied connections across gaps or between lines. All timestamps below are rendered in Europe/London.</p>
      ${shown.length ? `<ol class="period-list">${shown.map(p => `<li class="period ${p.unknown ? 'unknown' : ''}"><div class="period-top">
        ${lineBadge(data.lines.find(l => l.id === p.line) || { id: p.line, label: p.line })}
        <time datetime="${esc(p.start)}">${esc(timeLabel(p.start))}</time><span aria-hidden="true">→</span><time datetime="${esc(p.end)}">${esc(timeLabel(p.end))}</time></div>
        <h3>${p.unknown ? 'Unknown disruption · not classified' : esc(p.status)} <span class="muted small">/ ${number(p.durationMinutes)} min in this fragment</span></h3>
        ${p.unknown ? '<p>Explicit known gap. Not included in observed status percentages or reason/duration inference.</p>' : `<p>${esc(p.reason || 'No reason stated in the source record.')}</p>`}
        <div class="chips"><span class="chip">${p.source === 'backfill-hc-gap' ? 'Unknown-gap backfill' : p.source === 'backfill' ? 'Backfill' : p.source === 'monitor' ? 'Monitor' : 'Other source'}</span>${p.startEstimated ? '<span class="chip">Estimated start</span>' : ''}${p.endEstimated ? '<span class="chip">Estimated end</span>' : ''}${p.clippedStart ? '<span class="chip">Clipped start</span>' : ''}${p.clippedEnd ? '<span class="chip">Clipped end</span>' : ''}${p.unknown ? '<span class="chip">Unknown, not observed</span>' : ''}</div>
        <details><summary>Record provenance</summary><p>Period ID: <code>${esc(p.id)}</code><br>Fragment ID: <code>${esc(p.fragmentId)}</code><br>Source: <code>${esc(p.source || 'Not recorded')}</code><br>Ended by: ${esc(p.endedBy || 'Not recorded')}<br>Service date: ${esc(p.date)}</p></details></li>`).join('')}</ol>` :
        `<p class="empty">${a.observed === 0 ? 'No matching period records. With no observed samples, this day cannot be called disruption-free.' : state.status !== 'all' ? 'No period fragments match this status filter. The day’s sampled counts above remain unfiltered.' : a.disrupted > 0 ? 'Sampled disruption exists, but no period records are available in this selection. Period recording and sampling are different evidence.' : 'No recorded disruption periods in this selection. That is not proof of uninterrupted service.'}</p>`}
      ${pages > 1 ? `<div class="pager"><button type="button" id="prev-page" ${state.page === 0 ? 'disabled' : ''}>Previous periods</button><span>Page ${state.page + 1} of ${pages} · ${pageSize} fragments per page</span><button type="button" id="next-page" ${state.page + 1 === pages ? 'disabled' : ''}>Next periods</button></div>` : ''}`;
    for (const [id, delta] of [['prev-page', -1], ['next-page', 1]]) $(`#${id}`)?.addEventListener('click', () => {
      state.page += delta; renderDay(); $('#day-detail h2').setAttribute('tabindex', '-1'); $('#day-detail h2').focus();
    });
    $('#selection-state').textContent = `Range ${dateLabel(state.from)}–${dateLabel(state.to)}. Selected day ${dateLabel(state.date)}. ${fragments.length} matching fragments; ${pct(a.coverage)} coverage.`;
  }
  function renderRange() {
    const a = aggregate(currentRows), known = uniquePeriods(currentPeriods), unknown = uniquePeriods(currentPeriods, { unknown: true });
    const reasons = reasonSummary(currentPeriods), durations = durationDistribution(currentPeriods);
    const endWeek = [...data.weeks].sort().reverse().find(w => w <= state.to) || data.defaultWeek;
    $('#range-analysis').innerHTML = `<div class="section-head"><div><p class="eyebrow">Selected range / ${dateLabel(state.from)}–${dateLabel(state.to)}</p><h2>Patterns in the recorded periods.</h2></div><p>These summaries cover the entire date range, not just the calendar’s selected day. Period status filter applies to counts, reasons and durations only.</p></div>
      ${a.coverage === null || a.coverage < .95 ? '<div class="notice"><strong>Incomplete observations.</strong> Reason and duration summaries describe recorded periods only and cannot establish how common disruptions were in the full service.</div>' : ''}
      <dl class="stats">${stat('Known matching periods', number(known.length), 'Unique period IDs across the selected range')}${stat('Known fragment minutes', number(known.reduce((n, p) => n + p.minutes, 0)), 'Sum across lines; not elapsed network time')}${stat('Unknown matching periods', number(unknown.length), 'Separate; excluded from reason and duration inference')}${stat('Daily-row coverage', pct(a.coverage), 'Independent of period-status filter; absent rows not counted')}</dl>
      <div class="split equal"><section><h3>What reasons were stated?</h3><p class="small muted">Keyword groups, not official root causes. Each known ID is counted once using its first non-empty stated reason; multiple keyword families form a separate category. Unknown records are excluded.</p>
      ${bars(reasons, { label: 'category' })}${table(['Heuristic category', 'Unique periods', 'Fragment minutes'], reasons.map(r => [esc(r.category), number(r.count), number(r.minutes)]), 'Stated-reason keyword groups')}</section>
      <section><h3>How long within this window?</h3><p class="small muted">One value per known period ID: the sum of its selected fragments. Range clipping can shorten a period. Estimates and boundary clipping remain visible in the day notebook; this is not a full-incident duration distribution.</p>
      ${known.length ? bars(durations) : '<p class="empty">No known matching periods to summarise. Unknown periods do not supply inferred durations.</p>'}
      ${table(['Selected-window duration', 'Unique periods'], durations.map(d => [esc(d.label), number(d.count)]), 'Known period duration distribution')}
      <p class="chart-note">${known.filter(p => p.estimated).length} known ID(s) contain estimated or clipped boundaries. ${unknown.length} unknown ID(s) excluded.</p></section></div>
      <div class="controls" style="margin-top:2rem"><button type="button" id="export">Download sampled daily-range summary CSV ↓</button><a class="section-link" href="./pulse.html?week=${esc(endWeek)}${state.line === 'all' ? '' : '&line=' + esc(state.line)}">Open pulse ending week of ${dateLabel(endWeek)} →</a></div>
      <p class="chart-note">CSV contains aggregated observed counts by line for the selected date range. It does not apply the period-status filter and does not contain raw reasons or period archives.</p>`;
    $('#export').addEventListener('click', () => downloadSummary(data, currentRows, `four-lines-${state.from}-${state.to}.csv`));
  }
  function render() {
    currentRows = selectDaily(data, state);
    currentPeriods = selectPeriods(data, state);
    renderCalendar(); renderDay(); renderRange();
  }
  $('#filters').addEventListener('submit', e => { e.preventDefault(); applyDates($('#from').value, $('#to').value); });
  for (const key of ['line', 'status']) $(`#${key}`).addEventListener('change', e => { state[key] = e.target.value; state.page = 0; render(); });
  $('#all-history').addEventListener('click', () => applyDates(data.range.from, data.range.to));
  $('#return-week').addEventListener('click', () => {
    state.date = week; applyDates(week, addDays(week, 4) > data.range.to ? data.range.to : addDays(week, 4));
  });
  render();
} catch (error) { showError(error); }
