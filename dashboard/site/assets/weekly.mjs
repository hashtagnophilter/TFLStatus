import { aggregate, addDays, comparison, selectDaily, selectPeriods, trend, uniquePeriods } from './model.mjs';
import { $, esc, pct, number, dateLabel, loadSnapshot, mountShell, renderMetadata, showError, weekOptions, lineBadge, stat, table, trendChart, downloadSummary } from './ui.mjs';
mountShell('weekly');
try {
  const data = await loadSnapshot();
  renderMetadata(data);
  const requested = new URLSearchParams(location.search).get('week');
  let week = data.weeks.includes(requested) ? requested : data.defaultWeek;
  let window = '12';
  $('#app').innerHTML = `<div class="controls"><label>Report week<select id="week">${weekOptions(data)}</select></label><label>Trend window<select id="window"><option value="12">Last 12 service weeks</option><option value="all">All available history</option></select></label><div class="grow"></div><button id="export" type="button">Download week summary CSV ↓</button></div><p class="visually-hidden" id="selection-state" role="status"></p><div id="report"></div>`;
  $('#week').value = week;
  function render() {
    const c = comparison(data, week);
    const a = c.current;
    const fragments = selectPeriods(data, { from: week, to: addDays(week, 4) });
    const known = uniquePeriods(fragments), unknown = uniquePeriods(fragments, { unknown: true });
    const delta = c.change;
    const headline = !c.safe ? (a.goodShare === null ? 'The week has too few observations to judge.' : `${pct(a.goodShare)} Good Service in the samples we could observe.`) :
      delta > .05 ? `Recorded Good Service share rose ${delta.toFixed(1)} percentage points.` :
      delta < -.05 ? `Recorded Good Service share fell ${Math.abs(delta).toFixed(1)} percentage points.` :
      'Recorded Good Service share was broadly unchanged.';
    const evidence = a.goodShare === null ? 'No eligible observed samples are available. A service-quality percentage cannot be calculated.' :
      `${pct(a.goodShare)} of eligible observed samples reported Good Service. ${number(a.closed)} closed samples are excluded from that denominator; ${number(a.other)} other-status samples remain separate.`;
    const warnings = [...new Set(c.issues)];
    $('#report').innerHTML = `<section class="section" aria-labelledby="headline"><p class="eyebrow">Week of ${dateLabel(week)} / ${dateLabel(addDays(week, 4))} inclusive</p><h2 id="headline" class="report-headline">${headline}</h2><p class="lede">${evidence}</p>
      ${!c.safe ? `<div class="notice"><strong>Previous-week change withheld.</strong> ${warnings.map(esc).join(' ')} Do not interpret an apparently high Good Service share as proof of better service when monitoring is incomplete.</div>` : `<p class="muted small">Compared with ${dateLabel(c.priorWeek)}: ${pct(c.previous.goodShare)} Good Service, ${pct(c.previous.coverage)} coverage. Both windows contain all comparable line-dates and meet the 95% coverage threshold; missing samples can still affect the result.</p>`}
      <dl class="stats">${stat('Good Service share', pct(a.goodShare), 'Sampled line-status share; not train punctuality')}${stat('Observation coverage', pct(a.coverage), `${number(a.observed)} of ${number(a.expected)} samples in supplied rows`)}${stat('Missing samples', number(a.missing), 'Supplied rows only; missing whole dates or lines flagged above')}${stat('Recorded periods', number(known.length), `${number(fragments.filter(p => !p.unknown).length)} known fragments; ${number(unknown.length)} unknown periods separate`)}</dl>
      <div class="split"><div><h3>The week in observed counts</h3>${table(['Classification', 'Samples', 'Interpretation'], [
        ['Good Service', number(a.good), 'Good ÷ (observed − closed)'],
        ['Disrupted', number(a.disrupted), 'Six defined disruption statuses'],
        ['Service Closed', number(a.closed), 'Excluded from the Good Service denominator'],
        ['Other status', number(a.other), 'Not silently counted as good or disrupted'],
        ['Missing', number(a.missing), 'Not observed; never assumed good']
      ], 'Selected-week sampled status counts')}</div><aside class="editorial-aside"><p class="eyebrow">A note before you compare</p><p class="big-quote">“Unobserved” is not the same thing as “uneventful”.</p><p class="small muted">Coverage is calculated from supplied expected counts. Entirely absent rows need the separate completeness check. Early archive weeks may not include all four lines.</p><p class="small muted">${number(a.knownUnknownMinutes)} flagged known-unknown minutes overlap missing data, not an additional observation total. ${number(unknown.length)} explicit unknown periods are excluded from status and reason inference.</p><a class="section-link" href="./explorer.html?week=${esc(week)}">Inspect the service days →</a></aside></div></section>
      <section class="section"><div class="section-head"><div><p class="eyebrow">01 / Perspective</p><h2>The longer view.</h2></div><p>Full service-day Good Service share across all four lines, ending in the selected week. Coverage changes can alter the mix of observations.</p></div>${trendChart(trend(data, { week, window }))}</section>
      <section class="section"><div class="section-head"><div><p class="eyebrow">02 / Line by line</p><h2>Unfold the detail.</h2></div><a class="section-link" href="./pulse.html?week=${esc(week)}">Compare hour-of-week patterns →</a></div>
      ${data.lines.map(l => {
        const rows = selectDaily(data, { week, line: l.id }), s = aggregate(rows), lc = comparison(data, week, l.id);
        const statuses = {};
        for (const r of rows) for (const [status, count] of Object.entries(r.statuses || {})) statuses[status] = (statuses[status] || 0) + count;
        return `<details class="line-report"><summary>${lineBadge(l)}<span class="line-rate">${pct(s.goodShare)} <span class="small muted">Good Service</span></span></summary><div class="detail-content">
        <p class="small muted">${pct(s.coverage)} coverage · ${number(s.missing)} missing samples in supplied rows · ${lc.safe ? `${lc.change >= 0 ? '+' : ''}${lc.change.toFixed(1)} percentage points versus previous week` : 'Previous-week change withheld: ' + lc.issues.map(esc).join(' ')}</p>
        ${table(['Service date', 'Good Service', 'Coverage', 'Disrupted samples', 'Missing samples'], rows.map(r => { const t = aggregate([r]); return [esc(r.date), pct(t.goodShare), pct(t.coverage), number(t.disrupted), number(t.missing)]; }), `${l.label}: daily observations`)}
        ${table(['Recorded status', 'Samples'], Object.entries(statuses).map(([name, count]) => [esc(name), number(count)]), `${l.label}: status breakdown`)}
        <a class="section-link" href="./explorer.html?week=${esc(week)}&line=${esc(l.id)}">Browse ${esc(l.label)}’s recorded periods →</a></div></details>`;
      }).join('')}</section>`;
    $('#selection-state').textContent = `Report updated: week of ${dateLabel(week)}. ${pct(a.coverage)} observation coverage.`;
  }
  $('#week').addEventListener('change', e => { week = e.target.value; render(); });
  $('#window').addEventListener('change', e => { window = e.target.value; render(); });
  $('#export').addEventListener('click', () => downloadSummary(data, selectDaily(data, { week }), `four-lines-week-${week}.csv`));
  render();
} catch (error) { showError(error); }
