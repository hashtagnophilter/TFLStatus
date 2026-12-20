# TfL Line Monitor (Azure Functions)

This project is an Azure Functions app that checks Transport for London (TfL) Underground line status and records disruption periods in Azure Table Storage.  
It is designed to detect when service changes from **Good Service** to a delay state, track how long the disruption lasts, and store that history for later reporting.

## Dashboard prototypes (local previews)

The new dashboard work is separate from the live collector. Three static previews
explore the same completed-week snapshot: a weekly report, **Tube Pulse**, and a
disruption explorer. See [WEB_DASHBOARD.md](WEB_DASHBOARD.md#local-prototypes)
for the read-only import and local preview commands.

`reliability_dashboard.html` is a separate, self-contained prototype for the
historical reliability report. Open it directly in a browser; it has no network
or package dependency. Its curated payload is traceable to
`analysis/reliability-findings-20261127.md` and includes line/tier comparisons, time
bands, uncertainty ranges, and the Hammersmith & City data-quality exception.

These are not live-status pages. The opening period is the latest completed
Monday-Friday service week, including Friday's service until Saturday 01:00 London
time. Historical gaps and estimated repairs are labelled rather than treated as
good service. Publishing and the proposed weekly automation remain separate,
explicit rollout steps.

## What this project does

- Monitors these lines with one shared routine (`run_status_check`):
  - Metropolitan
  - Bakerloo
  - Hammersmith & City
  - Circle
- Polls every 2 minutes, **weekdays 05:00–01:00 London time** only (Friday's late tail runs until Saturday 01:00; nothing runs at weekends or overnight)
- Makes one TfL API call per run for all four lines (`/Line/metropolitan,bakerloo,hammersmith-city,circle/Status`)
- Appends a status history row per line to the shared `TFLState` table
- Writes delay events to per-line delay tables:
  - `MetropolitanLineDelays` (or `TABLE_NAME` app setting; production uses `MetLineDelays`)
  - `BakLineDelays`
  - `HCDelays`
  - `CircleDelays`

### Schedule

Timer triggers on Linux Flex Consumption use UTC, so two triggers cover the London window and the code drops the extra hour that GMT/BST adds:

| Function | NCRONTAB (UTC) | Covers |
|---|---|---|
| `TfLStatusMonitor` | `0 */2 4-23 * * 1-5` | Mon–Fri daytime and evening |
| `TfLStatusMonitorLate` | `0 */2 0 * * 2-6` | 00:00–01:00 after each weekday |

`in_collection_window()` checks the time in `Europe/London`. Runs outside the window return straight away without calling TfL or storage.

## Storage tables

| Table | Keys | Contents |
|---|---|---|
| `TFLState` | PK = line id, RK = `status_<unix epoch>` | One row per line per poll: `timestamp` (naive UTC), `previous_status`, `severity`, `reason`. **`previous_status` is misnamed: it holds the status at that poll.** The name is kept because the dashboard reads it. |
| `TFLLatest` | PK = `latest`, RK = line id | Pointer to each line's latest poll: `status`, `severity`, `last_seen` and any open delay (`open_delay_pk`, `open_delay_rk`, `open_delay_start`). Each run reads this in one query instead of scanning `TFLState`. It is rebuilt automatically from the last 2 days of `TFLState` if missing. |
| Delay tables | PK = UTC date `YYYY-MM-DD`, RK = `<line id>_<epoch>` | One row per delay period (see below). |

## Delay tracking behavior

Tracked statuses: `Minor Delays`, `Severe Delays`, `Part Suspended`, `Planned Closure`, `Suspended`, `Part Closure`.

- A **delay opens** when a line's status becomes a tracked status, from any other status.
- A **delay closes** at the first poll showing a different status, whatever it is (for example `Good Service`, `Service Closed` or another tracked status). The row gets `end_time`, `duration_minutes` (rounded from `start_time`), `ended_by` = the new status and `end_estimated = false`.
- A **severity change** closes the current row and opens a new one.
- A **polling break** of more than 10 minutes (overnight, weekend or outage) closes any open delay at the last poll + 2 minutes, with `ended_by = "not observed"` and `end_estimated = true`. If the line is still delayed, a new row opens.

Delay rows also store `timestamp`, `severity`, `reason` and `affected_stops` (JSON list). Rows added by the backfill have `source = "backfill"` or `"backfill-hc-gap"`.

## Logging and cost

Logging is kept to the minimum needed:

- `host.json` sets the default level to `Warning`. It keeps `Host.Results` (one request record per run with success or failure and duration) and `Information` from the two functions' own code.
- The function code logs at `INFO` only when a delay starts or ends. Failures are logged as warnings or errors.
- Azure SDK (`azure`) and `urllib3` loggers are set to `WARNING`, so storage HTTP requests are not logged.
- Performance counters, dependency tracking and custom metrics are off.

If one line fails, the other lines are still processed. The run is then marked as failed.

## Backfilling delay history

`backfill_delays.py` is a one-off local script. It rebuilds delay periods from `TFLState` using the same rules as the live monitor:

- fills in missing end times
- fixes durations that were rounded down
- adds periods that were never recorded, including `Suspended` and `Part Closure`
- adds `Unknown delay (not recorded)` rows to `HCDelays` for polls lost to the old `H&CDelays` table-name bug

It never changes `TFLState`. Every write is an idempotent upsert or merge, so it is safe to re-run.

```bash
export STORAGE_CONNECTION_STRING="..."            # do not commit
.venv/bin/python backfill_delays.py --met-table MetLineDelays          # dry run: counts + CSV preview
.venv/bin/python backfill_delays.py --met-table MetLineDelays --apply  # backs up each table, then writes
```

The preview and backups are written to `backfill_backups/<timestamp>/`, which is git- and deploy-ignored. Run it when the monitor is outside its collection window.

## Requirements

- Python 3.x
- Azure Functions Core Tools
- Azure subscription + existing Function App
- Azure Storage account connection string

Python package dependencies are listed in `requirements.txt`:

- `azure-functions`
- `azure-data-tables`
- `requests`
- `tzdata` (London time zone data for the collection window)

## Configuration (App Settings)

Set these in Azure Function App settings (and in `local.settings.json` for local development):

- `STORAGE_CONNECTION_STRING` (required)
- `TABLE_NAME` (optional; used by Metropolitan monitor, default `MetropolitanLineDelays`)

Used only by local scripts (`generate_visualisations.py`):

- `DASHBOARD_BLOB_CONNECTION_STRING` (optional; if omitted, dashboard publishing falls back to `STORAGE_CONNECTION_STRING`)
- `DASHBOARD_BLOB_CONTAINER` (optional; defaults to `$web`)
- `PUBLISH_TO_BLOB` (optional; set to `true` to upload the public dashboard assets)

> Important: `local.settings.json` contains local secrets and should not be committed.

## Local development quick start

1. Create and activate a Python virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure `local.settings.json` with valid local settings.
4. Start the Functions host:
   ```bash
   func start
   ```

## Command Palette reminder: deploy updates to Azure (`tfl-metropolitan-monitor`)

When you update this script and want to push changes to Azure from VS Code:

1. Open Command Palette (`Cmd+Shift+P` on macOS / `Ctrl+Shift+P` on Windows/Linux)
2. Run: **Azure Functions: Deploy to Function App...**
3. Select function app: **`tfl-metropolitan-monitor`**
4. Confirm deployment when prompted
5. (Optional) Run: **Azure Functions: Sync Triggers** after deployment

Or from a terminal: `func azure functionapp publish tfl-metropolitan-monitor`. `.funcignore` keeps tests, local scripts, timeliness code and data out of the deployment package.

## Publishing this repo to GitHub

This workspace is already set up as a git repository and already has an `origin` remote configured. Before publishing:

1. Review files with `git status`
2. Commit your changes
3. Create a GitHub repository
4. Push to GitHub:
   ```bash
   git branch -M main
   git push -u origin main
   ```

## Train Timeliness Monitor (Proof of Concept)

A separate module (`train_timeliness.py`) calculates real-time on-time performance for monitored lines by comparing TFL arrival predictions against scheduled timetable data.

### How it works

1. **Fetches arrival predictions** from `GET /Line/{id}/Arrivals` — real-time predicted arrival times for trains at monitored stations
2. **Fetches timetable data** from `GET /Line/{id}/Timetable/{stationId}` — the scheduled departure times
3. **Matches each prediction** to the nearest scheduled time (within a 15-minute window)
4. **Calculates variance** — positive = late, negative = early, within ±120 seconds = on time
5. **Persists snapshots** as timestamped JSON files for historical tracking
6. **Generates an HTML report** with:
   - Per-line on-time percentage with ✅/⚠️/❌ indicators
   - SVG sparkline showing on-time % over time
   - Stacked distribution bar (early / on time / late)
   - Station-level breakdown table

### Running locally

```bash
pip install -r requirements.txt
python train_timeliness.py
```

This creates `timeliness_data/` (JSON snapshots) and `timeliness_report.html`.

A sample `timeliness_report.html` generated from synthetic timetable/prediction data is checked into the repo for quick reference to the layout and metrics. Running `python train_timeliness.py` against the live TfL API will regenerate the report and populate `timeliness_data/` with real snapshots.

### Isolation from `tfl-metropolitan-monitor`

Timeliness logic is **not** registered in `function_app.py` and is excluded from the deployment by `.funcignore`, so it no longer runs in the status-monitor Function App. `timeliness_function_app.py` is kept in the repo for future use. It reads `TIMELINESS_BLOB_CONNECTION_STRING` (falling back to `STORAGE_CONNECTION_STRING`, then `AzureWebJobsStorage`) and `TIMELINESS_BLOB_CONTAINER` (default `$web`).

To keep deployments isolated, run timeliness as a separate process:

- locally via `python train_timeliness.py`, or
- via `.github/workflows/train-timeliness.yml` (scheduled GitHub Actions workflow).

### Running tests

```bash
python -m unittest tests.test_train_timeliness -v
python -m unittest discover -s tests   # full suite
```

### Publishing the line status dashboard to Azure Storage static website hosting

1. Set `STORAGE_CONNECTION_STRING` for the storage account that holds your TfL tables.
2. Set `PUBLISH_TO_BLOB=true`.
3. Optionally set `DASHBOARD_BLOB_CONNECTION_STRING` or `DASHBOARD_BLOB_CONTAINER` if you want to publish somewhere other than the default `$web` container.
4. Run:
   ```bash
   python generate_visualisations.py
   ```

This generates `tfl_status_dashboard.html`, `tfl_status_dashboard_v2.html`, and `latest_dashboard_data.json`.

When publishing is enabled, the script uploads:

- `index.html`
- `tfl_status_dashboard_v2.html`
- `latest_dashboard_data.json`

to the Azure Storage static website container so the dashboard is publicly viewable on the internet.
