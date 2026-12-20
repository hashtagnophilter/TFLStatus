TFL Status — Web dashboard deployment

## Local prototypes

The original published dashboard below is retained unchanged. The new
`dashboard/` package prepares local, static previews without deploying anything:

The separate `tfl_status_dashboard.html` is a historical standalone view of
the reviewed reliability analysis. Its data currently ends on the last complete
service day, 27 November 2026; it is not live. It uses three comparable lines
and shows Hammersmith & City as a data-quality exception. Its charts still
require the externally hosted Chart.js libraries. The corresponding historical
report is `analysis/reliability-findings-20261127.md`; the main findings report
has since been updated.

After generating a fresh analysis with `.venv/bin/python -m analysis.run_analysis`,
refresh its embedded aggregates without downloading or publishing anything:

```bash
.venv/bin/python -m analysis.build_legacy_dashboard
```

The refresh requires the ignored `analysis/output/analysis/` files, checks the
report hash and reconciles the displayed aggregates with the analysis. It does
not export the raw polls. Running `generate_visualisations.py` separately
overwrites `tfl_status_dashboard.html` with the legacy calculations, so run the
reviewed-analysis refresh again afterwards.

| Page | Purpose |
|---|---|
| `index.html` | Compare the three concepts |
| `weekly.html` | An editorial weekly report and line details |
| `pulse.html` | Trends, London-time heatmaps and simultaneous disruption |
| `explorer.html` | A clickable calendar and disruption-period details |

### Build and preview

Use the existing Python environment and dependencies. For the initial historical
import, supply `STORAGE_CONNECTION_STRING` privately in the environment, then run:

```bash
.venv/bin/python -m dashboard.build --download
.venv/bin/python -m http.server 8765 --bind 127.0.0.1 --directory .dashboard-output
```

Open http://127.0.0.1:8765/ in a browser. Do not open the HTML directly using
`file://`: the pages fetch a sibling `snapshot.json`.

The import reads `TFLState` and the four delay tables; it never modifies them.
Production Metropolitan data uses `MetLineDelays` (the builder's default,
overridable with `--met-table`). Raw inputs stay in the ignored
`.dashboard-cache/` directory. Only the prepared static site and compact summary
are copied into `.dashboard-output/`. Serve that output directory, **not the
repository or private cache**. Both directories are excluded from Function App
deployments.

After importing, regenerate from the cache without credentials or network reads:

```bash
.venv/bin/python -m dashboard.build
```

`--as-of 2026-11-30T15:00:00Z` makes a report reproducible. It does not include
the current partial week. A stale input cache stops the build rather than
mislabeling old data as current. An explicit historical reimport can use another
directory **inside** `.dashboard-cache/`, for example
`--download --cache-dir .dashboard-cache/reimport`; this is not the planned
incremental weekly updater.

Run the focused Python checks with:

```bash
.venv/bin/python -m unittest tests.test_dashboard_metrics tests.test_dashboard_build
node --test tests/test_dashboard_model.mjs
```

### What the numbers mean

- Every historical date is evaluated against the same weekday
  **05:00-01:00 Europe/London** window, accounting for GMT and BST. After-midnight
  observations belong to the preceding service day.
- Each full service day has 600 expected two-minute slots per line. The latest
  observation wins if a slot is duplicated. Missing slots are not good service;
  line histories have different start dates.
- **Good Service share** is the number of Good Service observations divided by
  observed non-closed observations. This measures line status, not individual
  trains arriving on time. Tracked disruptions, other statuses, Service Closed,
  and missing observations are distinguished.
- Estimated disrupted **line-minutes** are two times the disrupted sample count.
  Adding four lines' minutes does not produce elapsed network-wide minutes.
- A **disruption period** is a recorded stretch at one severity, not necessarily
  a separate incident. Periods are clipped to service-day boundaries. Unknown
  Hammersmith & City backfill periods and estimated boundaries stay labelled.
- Reported reasons are TfL text. Keyword grouping is a convenience, not a proven
  root-cause analysis. Simultaneous disruption does not prove one line caused
  another line's disruption.

`snapshot.json` contains versioned metadata, line definitions, daily counts,
hourly counts, disruption-period fragments, pairwise overlap counts and quality
notes. The hourly array order is
`[hour, expected, observed, good, disrupted, closed, other]`.
Daily `knownUnknownMinutes` flags historical unknown intervals; it is not added
to the observed disruption numerator. Keep raw source files and credentials out
of public assets.

### Publishing later, without a new server

The proposed deployment reuses `tflmetropolitandata` in resource group
`tfl-monitor`, not the Function App's `tflmetropolitanmonitor` resource group.
The website's existing HTTPS address is sufficient; no paid CDN, custom domain,
application server, hosted database or dashboard subscription is required.

After choosing a prototype and explicitly approving publication, a dedicated
GitHub Actions workflow can refresh once weekly, with a manual rerun option.
It should use Azure OIDC access, private completed-week aggregates, bounded
incremental reads and validation before updating the entry page. No browser
should ever query Table Storage or trigger the monitor. The retired timeliness
workflow must stay disabled.

Azure Storage has no separate static-website hosting charge, but storage,
transactions and applicable outbound transfer are chargeable. Standard
GitHub-hosted runner compute is free for this public repository. The working
budget is **under GBP 1/month extra at modest portfolio traffic**, not a price
guarantee, a hard cap, or the total collector budget. Check actual workload and
current rates before rollout. Weekly automation is **not enabled** by building
the prototypes.

## Legacy published dashboard

Summary

This branch (web-dashboard) adds public hosting for the line-status dashboard using Azure Storage static website hosting. Changes include:

- generate_visualisations.py: builds a separate JSON payload (latest_dashboard_data.json), generates a data-driven HTML (tfl_status_dashboard_v2.html), and can publish artifacts to the $web container.
- Tests: added tests/test_generate_visualisations.py covering payload creation and publishing call paths.
- README updates: document new env vars and publish workflow.

Public URL

The site is published at:
https://tflmetropolitandata.z33.web.core.windows.net/

The site's index.html is a copy of the line-status dashboard (tfl_status_dashboard_v2.html), uploaded by generate_visualisations.py when publishing. The timeliness function used to overwrite index.html every 2 minutes; it is no longer deployed. The timeliness files (timeliness_report.html, latest_summary.json, snapshots/) are not used by the status dashboard.

The dashboard fetches its data from:
https://tflmetropolitandata.z33.web.core.windows.net/latest_dashboard_data.json

How the JSON links to the page

- The generated HTML (tfl_status_dashboard_v2.html) loads a small JS snippet that fetches latest_dashboard_data.json from the same origin (no CORS necessary).
- Charts and page content are rendered client-side from that JSON payload.

Publish / run locally

1. Set STORAGE_CONNECTION_STRING in your environment (do not commit secrets).
2. Optionally set DASHBOARD_BLOB_CONNECTION_STRING or DASHBOARD_BLOB_CONTAINER to override where files are published.
3. Enable publishing and run:

   export PUBLISH_TO_BLOB=true
   python generate_visualisations.py

Security note

No storage keys, connection strings, or secrets are committed in this branch. Always set credentials via environment variables or Azure-managed identities before publishing.
