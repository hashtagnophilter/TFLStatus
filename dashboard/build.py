"""Read-only import and local static preview builder.

Run `python -m dashboard.build --help`. No command in this module uploads files.
"""

import argparse
import json
import logging
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from azure.data.tables import TableServiceClient

from .metrics import (
    DELAY_FIELDS, LINES, STATE_FIELDS, build_snapshot, completed_week, iso_utc, parse_utc,
)

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".dashboard-cache"
OUTPUT = ROOT / ".dashboard-output"
TABLES = {
    "metropolitan": "MetLineDelays", "bakerloo": "BakLineDelays",
    "circle": "CircleDelays", "hammersmith-city": "HCDelays",
}

for _logger in ("azure", "urllib3"):
    logging.getLogger(_logger).setLevel(logging.WARNING)


def _write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, separators=(",", ":"), ensure_ascii=True), encoding="utf-8")
    temporary.replace(path)


def import_history(connection_string, cache, now, met_table="MetLineDelays"):
    """An explicit, one-time import; cache reuse never silently triggers Azure reads."""
    if (cache / "import.json").exists():
        raise ValueError("An import already exists. Reuse it without --download; choose another cache directory for an explicit rebuild.")
    _, cutoff = completed_week(now)
    upper_key = f"status_{int(cutoff.timestamp())}"
    tables = {**TABLES, "metropolitan": met_table}
    cache.mkdir(parents=True, exist_ok=True)
    counts = {}
    with TableServiceClient.from_connection_string(connection_string) as service:
        state_client = service.get_table_client("TFLState")
        for line, _, _ in LINES:
            count = 0
            path = cache / f"{line}.ndjson"
            temporary = path.with_suffix(".ndjson.tmp")
            with temporary.open("w", encoding="utf-8") as destination:
                rows = state_client.query_entities(
                    "PartitionKey eq @line and RowKey ge @lower and RowKey lt @upper",
                    parameters={"line": line, "lower": "status_0", "upper": upper_key},
                    select=list(STATE_FIELDS), results_per_page=1000,
                )
                for entity in rows:
                    destination.write(json.dumps(dict(entity), separators=(",", ":")) + "\n")
                    count += 1
            temporary.replace(path)
            counts[line] = count
            print(f"Imported {line}: {count:,} observations", flush=True)
        delays = {}
        upper_date = (cutoff + timedelta(days=1)).date().isoformat()
        for line, table in tables.items():
            rows = service.get_table_client(table).query_entities(
                "PartitionKey lt @end", parameters={"end": upper_date},
                select=list(DELAY_FIELDS), results_per_page=1000,
            )
            delays[line] = [dict(row) for row in rows]
            print(f"Imported {table}: {len(delays[line]):,} disruption records", flush=True)
        _write_json(cache / "delays.json", delays)
    _write_json(cache / "import.json", {
        "schemaVersion": 1, "cutoffExclusive": iso_utc(cutoff),
        "importedAt": iso_utc(now), "counts": counts, "tables": tables,
    })


def cached_states(cache):
    for line, _, _ in LINES:
        with (cache / f"{line}.ndjson").open(encoding="utf-8") as source:
            for row in source:
                yield json.loads(row)


def validate_paths(cache, output):
    cache, output = cache.resolve(), output.resolve()
    if cache == output or cache in output.parents or output in cache.parents:
        raise ValueError("The private cache and public preview output must be separate, non-nested directories")
    return cache, output


def build_preview(cache, output, now):
    cache, output = validate_paths(cache, output)
    metadata = json.loads((cache / "import.json").read_text(encoding="utf-8"))
    if metadata.get("schemaVersion") != 1:
        raise ValueError("Unsupported import schema; an explicit reimport is required")
    _, cutoff = completed_week(now)
    if parse_utc(metadata["cutoffExclusive"]) < cutoff:
        raise ValueError("The private import does not cover this completed week; explicitly import into a new cache directory.")
    delays = json.loads((cache / "delays.json").read_text(encoding="utf-8"))
    snapshot = build_snapshot(cached_states(cache), delays, now)
    current_week = [row for row in snapshot["daily"] if row["week"] == snapshot["defaultWeek"]]
    if not current_week or any(
        not any(row["line"] == line and row["observed"] for row in current_week)
        for line, _, _ in LINES
    ):
        raise ValueError("A monitored line has no observations in the latest completed week; not labelling an empty report as current")
    output.mkdir(parents=True, exist_ok=True)
    site = ROOT / "dashboard" / "site"
    if site.is_dir():
        shutil.copytree(site, output, dirs_exist_ok=True)
    _write_json(output / "snapshot.json", snapshot)
    print(f"Snapshot: {snapshot['range']['from']} through Friday {snapshot['dataThroughFriday']}")
    print(f"{len(snapshot['daily']):,} day/line summaries; {len(snapshot['periods']):,} period fragments")
    print(f"Snapshot JSON: {(output / 'snapshot.json').stat().st_size:,} bytes")
    print(f"Local output: {output}")
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Explicit one-time read-only historical import from Azure")
    parser.add_argument("--cache-dir", type=Path, default=CACHE, help="Private ignored input cache")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT, help="Generated local static previews")
    parser.add_argument("--met-table", default="MetLineDelays", help="Production Metropolitan delay table")
    parser.add_argument("--as-of", help="Reproducible UTC report date, e.g. 2026-11-30T15:00:00Z")
    args = parser.parse_args()
    now = parse_utc(args.as_of) if args.as_of else datetime.now(timezone.utc)
    try:
        validate_paths(args.cache_dir, args.output_dir)
        if args.download:
            connection = os.environ.get("STORAGE_CONNECTION_STRING")
            if not connection:
                raise ValueError("Set STORAGE_CONNECTION_STRING privately in the environment")
            import_history(connection, args.cache_dir, now, args.met_table)
        build_preview(args.cache_dir, args.output_dir, now)
    except (ValueError, FileNotFoundError) as error:
        parser.exit(1, f"Dashboard build stopped: {error}\n")


if __name__ == "__main__":
    main()
