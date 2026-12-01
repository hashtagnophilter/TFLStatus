# TfL monitor: a plain-English guide

This guide describes the project before and after the changes deployed on
28 November 2026. It covers the four lines being monitored: Metropolitan,
Bakerloo, Hammersmith & City, and Circle.

**A useful distinction:** Azure Table Storage is like a collection of
spreadsheets containing the actual status and delay records. Azure Blob
Storage is like a folder of files: this project uses it for the public website
and its prepared dashboard data. Diagnostic logs are separate again: they
describe how the program ran and can also cost money.

## New dashboard previews

There are now three local dashboard concepts to compare: a weekly report,
**Tube Pulse** for patterns and heatmaps, and a disruption explorer. They use the
same prepared data, not separate or invented figures. The comparison page is
described in [WEB_DASHBOARD.md](WEB_DASHBOARD.md#local-prototypes).

Think of each as a report saved as a web page. Clicking a chart explores that
saved report; it does not wake up Azure Functions or ask the database for more
data. The report stops at the last completed Friday service, including trains'
service-status observations until Saturday 01:00 London time. It is not a live
travel-information service or a measurement of individual trains' punctuality.

Missing checks and estimated historical repairs are labelled. In particular,
missing Hammersmith & City records do not become "Good Service". The prototypes
are for local review first: they do not replace the existing public website or
turn on a weekly update job. Once a design is chosen, the plan is to refresh a
small report once a week and reuse the Azure file hosting already in place,
rather than pay for a new server.

## Before: how it worked

There were four separate line-monitoring functions, one per line. Each timer
fired every two minutes, including weekends; the functions checked whether it
was a weekday *after* waking up. On weekdays they also checked overnight.
Each function asked TfL for its line's status, looked through that line's
entire status history to find the previous status, then saved a new status
record and, when needed, a delay record.

That history grew every day, making each search slower and more expensive.
Diagnostic logging was also very noisy, especially before the logging change
on 11 November. A bug meant that most longer delays never received an end
time. Some types of disruption were missed, and a table-name bug caused gaps
in Hammersmith & City records.

There was also a separate **train timeliness experiment**, intended to compare
predicted train arrivals with timetables. Its timer ran in two Azure apps but
was not producing useful timetable results. It saved website files and
snapshots; one of those files repeatedly replaced the line-status website's
home page.

```mermaid
flowchart LR
    Clock["Timers every 2 minutes<br/>including weekends"]
    Lines["Four separate line monitors<br/>one for each line"]
    TfL["TfL status information"]
    History["Table Storage<br/>status history"]
    Delays["Table Storage<br/>four delay tables"]
    Logs["Azure diagnostic logs<br/>and monitoring costs"]
    Timers["Timeliness timers<br/>in two Azure apps"]
    Times["TfL arrivals<br/>and timetables"]
    Timeliness["Timeliness snapshots<br/>and report files"]
    Website["Website home page"]
    Generator["Manual dashboard generator"]
    Dashboard["Dashboard page<br/>and prepared data"]
    Reader["Website visitor"]

    Clock --> Lines
    Lines -->|ask separately| TfL
    Lines -->|scan all past records| History
    Lines -->|save status| History
    Lines -->|save delays| Delays
    Lines --> Logs
    Timers --> Times
    Timers --> Timeliness
    Timers --> Logs
    Timeliness -->|overwrote| Website
    History --> Generator
    Delays --> Generator
    Generator --> Dashboard
    Dashboard --> Website
    Website --> Reader
```

## What changed

- One shared monitor now asks TfL for **all four lines in one request**.
  Two small timers start that same monitor at different times of day.
- Collection is every two minutes from **05:00 on a weekday until 01:00 the
  following morning**, London time. This includes Friday night into Saturday
  until 01:00; it does not include Sunday night. A few timer wake-ups outside
  those hours return immediately without asking TfL or accessing the tables.
- A small `TFLLatest` table remembers the last status and any open delay.
  The monitor no longer has to search the whole history on every check.
- Delay records now cover **Suspended** and **Part Closure** as well as Minor
  Delays, Severe Delays, Part Suspended and Planned Closure. A change to any
  other status, including Service Closed, ends the current delay.
- When a gap between checks exceeds ten minutes, the next successful check
  closes an open delay at the last recorded check plus two minutes. This end
  is marked as an estimate; it is not the known actual end.
- Diagnostic logging was reduced. The Azure app was configured with less
  memory, and a daily limit was set on its Log Analytics workspace. These
  changes aim to reduce costs; the actual bill still needs checking.
- Historical delay records were repaired where the status history allowed it.
  Missing Hammersmith & City periods were labelled **unknown**, rather than
  inventing their severity. The original status history was not changed.
- The duplicate timeliness resource group and the timeliness website files
  were removed from Azure. The experiment's source files remain in the project
  for possible future use. The website home page was restored to the status
  dashboard.

## Now: what runs and what is available

```mermaid
flowchart LR
    Clock["Two timers<br/>weekday collection window"]
    Monitor["Shared status monitor<br/>one check for four lines"]
    TfL["TfL status information"]
    Latest["Table Storage<br/>latest status and open delay"]
    History["Table Storage<br/>status history"]
    Delays["Table Storage<br/>four delay tables"]
    Logs["Azure monitoring<br/>requests, warnings and delay events"]
    Generator["Dashboard generator<br/>run manually"]
    Website["Blob Storage website<br/>page and prepared data"]
    Reader["Website visitor"]
    Export["Export tool<br/>local copies"]
    Repair["Backfill tool<br/>manual, with preview and backups"]
    Legacy["Retained timeliness experiment<br/>not in the live status app"]
    Support["Tests, settings, documentation<br/>and development files"]

    Clock --> Monitor
    Monitor -->|one request| TfL
    Monitor <--> Latest
    Monitor --> History
    Monitor --> Delays
    Monitor --> Logs
    History --> Generator
    Delays --> Generator
    Generator -->|publish when requested| Website
    Website --> Reader
    History --> Export
    Delays --> Export
    History --> Repair
    Repair -->|only if explicitly applied| Delays
    Support -.-> Monitor
    Legacy -.->|separate local or GitHub workflow| TfL
```

The website **does not automatically update** when new status records arrive.
The dashboard generator must be run and published again to refresh its
prepared data. As checked on 28 November 2026, the published dashboard data
was last generated on 31 May 2026, so it did not yet include the repair.

## What each project file does

Files in a folder with the same purpose are grouped together here; individual
snapshot and test files do not need to be operated separately.

| File or group | Purpose | Runs automatically in the live status app? |
|---|---|---|
| `function_app.py` | The two timers, shared TfL check, status history and delay tracking. | **Yes** |
| `host.json` | Controls the Functions host and how much it logs. | **Yes**, as configuration |
| `requirements.txt` | Lists software libraries needed to run the Python programs. | Used when the app is built |
| `generate_visualisations.py` | Reads the stored data, calculates statistics and creates the dashboard; can publish it to the website. | No; run separately |
| `tfl_status_dashboard.html`, `tfl_status_dashboard_v2.html`, `latest_dashboard_data.json` | Saved dashboard pages and prepared chart data. The website uses the v2 page and JSON. | No; generated/published files |
| `backfill_delays.py` | Reconstructs missing delay information from status history. It previews first; applying changes is a separate choice. | No |
| `backfill_backups/` | Local previews and backups made by the backfill; ignored by Git. | No |
| `export_tfl_data.py` | Downloads the status and delay tables as JSON and CSV files, plus a zip archive. | No |
| `train_timeliness.py`, `timeliness_function_app.py` | The separate timeliness experiment and its timer wrapper. | **No**; excluded from the status app |
| `timeliness_data/`, `timeliness_report.html`, `web/index.html` | Saved experiment snapshots, report and old landing page. They remain in the project, not the current Azure website. | No |
| `.github/workflows/train-timeliness.yml` | A separate GitHub Actions schedule/manual workflow for the timeliness experiment; its current activity depends on GitHub settings and runs. It is not the Azure status monitor. | No |
| `tests/` | Automated checks for the monitor, exports, dashboard, backfill and timeliness experiment; includes shared test helpers. | No |
| `README.md`, `WEB_DASHBOARD.md`, `PROJECT_GUIDE.md` | Project instructions, website details and this guide. | No |
| `.github/copilot-instructions.md`, `.skills/clean-SKILL.md` | Guidance for development assistants and related tooling. | No |
| `.funcignore`, `.gitignore` | Lists of files to leave out of Azure deployment or Git tracking. | Used during deployment or development |
| `.vscode/` | Editor launch, task and extension settings. | No |
| `query_data.csv` | A saved sample of diagnostic log output, not the live status database. | No |
| `tflstatus.zip` | An older packaged copy of project files, not the current live app. | No |
| `local.settings.json`, `.venv/`, `.python_packages/`, `__pycache__/`, `.DS_Store` | Local settings, installed libraries, generated Python files and computer metadata. Local settings may contain secrets; do not share them. | No |

## What is saved: the data schema

A **record** means one saved row. A **field** is a piece of information in
that row; together the fields are the dimensions you can use to filter or
group the data. The unusual names below are the actual saved field names.
Times in the monitor's records are UTC, without a timezone suffix.

### 1. Status history: `TFLState` table

One record is normally saved **per line, per successful check**.

| Field | Meaning | Example |
|---|---|---|
| `PartitionKey` | Line identifier, used to group records. | `metropolitan` |
| `RowKey` | Unique identifier containing the check time as a number. | `status_1769061840` |
| `timestamp` | When the check took place, UTC. | `2026-01-22T06:04:00` |
| `previous_status` | The status **at this check**, despite the misleading name. | `Minor Delays` |
| `severity` | TfL's numeric status code. | `9` |
| `reason` | TfL's description of the disruption, if provided. | A signal failure |

This table does **not** store affected stations or additional simultaneous
statuses: the monitor uses the first status returned for each line.

### 2. Latest state: `TFLLatest` table

One record per line acts like a bookmark so the monitor can quickly resume.
It contains `PartitionKey` (`latest`), `RowKey` (the line), `status`,
`severity`, and `last_seen` (the last check time). When a delay is open, it
also contains `open_delay_pk`, `open_delay_rk` and `open_delay_start`, which
identify the delay record and its start time. Those open-delay fields are
absent when there is no open delay.

### 3. Delay tables: one record per disruption period

Production tables are `MetLineDelays`, `BakLineDelays`, `HCDelays` and
`CircleDelays`. A record is created when a tracked disruption starts and
updated when it ends. An ongoing delay has no end information yet.

| Field | Meaning |
|---|---|
| `PartitionKey` | UTC date the delay started, for example `2026-01-22`. |
| `RowKey` | Line identifier plus a numeric start-time identifier. |
| `timestamp`, `start_time` | When the delay was first seen, UTC. |
| `severity`, `description` | Status description, such as `Minor Delays`. In these tables `severity` is text, unlike the numeric code in `TFLState`. |
| `reason` | TfL's explanation, if supplied. |
| `affected_stops` | List of affected station names, if TfL supplied them. |
| `end_time`, `duration_minutes` | When the period ended and its rounded duration in minutes; absent while open. |
| `ended_by` | The next status, or `not observed` if collection stopped. |
| `end_estimated` | Whether the end time was estimated because of a gap. |
| `source` | Present on repaired rows: `backfill` or `backfill-hc-gap`. |
| `start_estimated` | Present on inferred Hammersmith & City gap rows to flag the estimated start. |

Fields can be missing on older records. Reconstructed records have an empty
affected-station list because those stations were not saved in `TFLState`.
Hammersmith & City gap records say **Unknown delay (not recorded)**: the
precise cause and severity are not known. Because no missing status-history
rows were invented, charts based on `TFLState` can still undercount those gaps.

### 4. Website files: Blob Storage

The website's `$web` folder contains `index.html` and
`tfl_status_dashboard_v2.html` (the page), plus
`latest_dashboard_data.json` (prepared statistics). The JSON is a summary,
not one raw record per check. Its fields include:

- `generatedAt`, `dateFrom`, `dateTo`, `totalChecks`, `totalDelays`: when it
  was prepared, the covered dates and summary counts.
- `weeklyTrend`, `heatmapData`, `calendarData`, `lineDailyData`, `allWeeks`:
  measures grouped by line, date, week, day or hour.
- `causeLabels`, `causeValues`, `peakOffpeak`, `correlation`, `streakDist`,
  `escalations`, `reliability`: summaries for causes, time-of-day comparisons,
  combined line disruption, disruption runs, changes in severity and service
  reliability.

The count `totalDelays` is derived from delay causes with recorded reasons,
so it should not be assumed to count every delay row.

### 5. Retained timeliness snapshots: project files, not the live monitor

The older experiment's `timeliness_data/snapshot_*.json` files contain a list
of line snapshots. Each includes `line_id`, `line_name`, `colour`,
`timestamp` and `stations`. Each station has its name, number of predictions,
on-time/early/late counts, on-time percentage, average difference in seconds,
and a `variances` list. When predictions can be matched, each variance can
include vehicle, destination, predicted and scheduled arrival, difference
in seconds, time to station, platform and direction. The retained
`latest_summary.json` provides a timestamp and line summaries.

These are historical experiment files, not evidence that the timeliness
function is currently collecting data. The old Azure snapshot blobs and
timeliness website files were deleted; the copies in the project remain.
