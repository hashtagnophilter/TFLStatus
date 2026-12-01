import { aggregate, selectDaily } from './model.mjs';
import { $, esc, pct, number, dateLabel, loadSnapshot, mountShell, renderMetadata, showError, lineBadge } from './ui.mjs';
mountShell('index');
try {
  const data = await loadSnapshot();
  renderMetadata(data);
  const a = aggregate(selectDaily(data, { week: data.defaultWeek }));
  $('#app').innerHTML = `<section class="section"><div class="section-head"><div><p class="eyebrow">Inside this snapshot</p><h2>Start with the boundaries.</h2></div><p>Coverage is part of the story, not a footnote. These concepts never fill archive gaps with invented service.</p></div>
    <dl class="stats"><div class="stat"><dt>Default report</dt><dd style="font-size:1.55rem">${dateLabel(data.defaultWeek)}<p>Monday of the selected service week</p></dd></div><div class="stat"><dt>Selected-week coverage</dt><dd>${pct(a.coverage)}<p>${number(a.observed)} / ${number(a.expected)} expected samples in supplied rows</p></dd></div><div class="stat"><dt>Service weeks available</dt><dd>${number(data.weeks.length)}<p>Missing observations remain missing</p></dd></div><div class="stat"><dt>Through Friday</dt><dd style="font-size:1.55rem">${dateLabel(data.dataThroughFriday)}<p>Includes the Saturday 01:00 service-day tail</p></dd></div></dl>
    <div class="chips">${data.lines.map(lineBadge).join('')}</div>
    <p class="gallery-snapshot">${dateLabel(data.range.from)}–${dateLabel(data.range.to)} · ${data.lines.length} archived lines · ${number(a.missing)} missing samples in the default week’s supplied rows. Missing entire rows are not counted in that figure. <a href="./weekly.html?week=${esc(data.defaultWeek)}">Read the report →</a></p></section>`;
} catch (error) { showError(error); }
