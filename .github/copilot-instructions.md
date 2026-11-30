# TfL status monitor

## Project and commands

- `function_app.py` is the Azure Functions status monitor; `host.json` controls
  host logging. `generate_visualisations.py` generates the static dashboard.
  `backfill_delays.py` is a local, opt-in historical repair tool.
- Run tests with `.venv/bin/python -m unittest discover -s tests`. Dependencies
  are listed in `requirements.txt`; run the smallest relevant tests during
  development and the full suite for changes affecting the monitor.
- `.funcignore` excludes tests, local scripts, dashboard assets, timeliness
  code, and backups from Function App deployments. The timeliness blueprint is
  not registered by the status monitor.

## Data and behavior

- Monitor Metropolitan, Bakerloo, Hammersmith & City and Circle with one TfL
  request per poll. Preserve two-minute collection during weekdays 05:00 to
  01:00 the following day, Europe/London. UTC timer schedules intentionally
  include some out-of-window invocations that return before making requests.
- `TFLState` stores one row per line and poll. Its `previous_status` field
  contains the status at that poll, despite its name; retain the field for
  dashboard compatibility. Timestamps are naive UTC.
- `TFLLatest` holds the latest per-line pointer and any open delay. Avoid
  unbounded scans of `TFLState` in the polling path. Keep pointer and delay
  updates compatible with the existing storage schema.
- Delay tables are `BakLineDelays`, `HCDelays`, `CircleDelays`, and the
  Metropolitan `TABLE_NAME` setting (code default `MetropolitanLineDelays`;
  production has used `MetLineDelays`). Preserve the existing row keys.
- Track the statuses defined in `DELAY_STATUSES`; a status change closes the
  open delay and records `ended_by`. A polling gap over 10 minutes closes it
  at the last poll plus two minutes with `end_estimated = true`.
- Preserve minimal telemetry: warnings and errors, delay events and host
  request results. Do not enable verbose Azure SDK HTTP logging or full
  response dumps.

## Azure and safety

- The known production Function App is `tfl-metropolitan-monitor` in resource
  group `tflmetropolitanmonitor`; its Log Analytics workspace is
  `workspace-tflmetropolitanmonitor`. Verify the subscription and current
  settings before taking action. The deploy command is
  `func azure functionapp publish tfl-metropolitan-monitor`.
- Local, GitHub and deployed code may differ. Inspect the worktree and compare
  the target deployment before publishing; preserve existing uncommitted work.
  Deploy only when requested or authorized. Do not commit unless asked.
- Never expose or commit secrets from Azure settings or `local.settings.json`.
  Confirm with the user before deleting Azure resources or blobs, or applying a
  backfill; preview changes and preserve backups before modifying data.
