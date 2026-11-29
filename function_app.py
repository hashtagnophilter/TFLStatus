import json
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import azure.functions as func
import requests
from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient, UpdateMode

# Azure SDK HTTP request/response logging was the main Log Analytics cost; keep only warnings.
for _noisy_logger in ("azure", "urllib3"):
    logging.getLogger(_noisy_logger).setLevel(logging.WARNING)


app = func.FunctionApp()

LONDON = ZoneInfo("Europe/London")
TFL_STATUS_URL = "https://api.tfl.gov.uk/Line/{line_ids}/Status"
STATE_TABLE = "TFLState"
LATEST_TABLE = "TFLLatest"
LATEST_PARTITION = "latest"
DELAY_STATUSES = frozenset({
    "Minor Delays",
    "Severe Delays",
    "Part Suspended",
    "Planned Closure",
    "Suspended",
    "Part Closure",
})
POLL_INTERVAL = timedelta(minutes=2)
MAX_POLL_GAP = timedelta(minutes=10)
BOOTSTRAP_LOOKBACK = timedelta(days=2)
NOT_OBSERVED = "not observed"


def delay_tables() -> dict:
    """Line id -> delay table. Line ids are also the TFLState partition and delay RowKey prefix."""
    return {
        "metropolitan": os.environ.get("TABLE_NAME", "MetropolitanLineDelays"),
        "bakerloo": "BakLineDelays",
        "hammersmith-city": "HCDelays",
        "circle": "CircleDelays",
    }


def in_collection_window(now_utc: datetime) -> bool:
    """Weekdays 05:00 until 01:00 the next morning, Europe/London."""
    local = now_utc.astimezone(LONDON)
    if local.hour >= 5:
        return local.weekday() <= 4
    if local.hour < 1:
        return 1 <= local.weekday() <= 5
    return False


# NCRONTAB runs in UTC on Linux, so the schedules cover both GMT and BST and
# in_collection_window() trims the surplus hour.
@app.timer_trigger(schedule="0 */2 4-23 * * 1-5", arg_name="timer", run_on_startup=False, use_monitor=False)
def TfLStatusMonitor(timer: func.TimerRequest) -> None:
    run_status_check(datetime.now(timezone.utc))


@app.timer_trigger(schedule="0 */2 0 * * 2-6", arg_name="timer", run_on_startup=False, use_monitor=False)
def TfLStatusMonitorLate(timer: func.TimerRequest) -> None:
    run_status_check(datetime.now(timezone.utc))


def run_status_check(now_utc: datetime) -> None:
    if not in_collection_window(now_utc):
        return

    connection_string = os.environ.get("STORAGE_CONNECTION_STRING", "")
    if not connection_string or len(connection_string) < 50:
        raise ValueError("STORAGE_CONNECTION_STRING is missing or invalid in App Settings")

    tables = delay_tables()
    try:
        response = requests.get(TFL_STATUS_URL.format(line_ids=",".join(tables)), timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        logging.error(f"TfL API error: {e}")
        return
    if not isinstance(data, list):
        logging.warning("TfL API returned no line data")
        return
    lines = {line.get("id"): line for line in data if isinstance(line, dict)}

    service = TableServiceClient.from_connection_string(connection_string)
    pointers = {e["RowKey"]: e for e in _query(service, LATEST_TABLE, f"PartitionKey eq '{LATEST_PARTITION}'")}
    now = now_utc.astimezone(timezone.utc).replace(tzinfo=None)

    failed = []
    for line_id, delay_table in tables.items():
        statuses = (lines.get(line_id) or {}).get("lineStatuses") or []
        if not statuses:
            logging.warning(f"{line_id}: no status in TfL response")
            continue
        try:
            _process_line(service, line_id, delay_table, statuses[0], pointers.get(line_id), now)
        except Exception as e:
            logging.error(f"{line_id}: {e}")
            failed.append(line_id)

    if failed:
        raise RuntimeError(f"Status check failed for: {', '.join(failed)}")


def _process_line(service, line_id: str, delay_table: str, line_status: dict, pointer, now: datetime) -> None:
    status = line_status.get("statusSeverityDescription", "Unknown")
    severity = line_status.get("statusSeverity", 10)
    reason = line_status.get("reason") or ""

    if pointer is None:
        pointer = _bootstrap_pointer(service, line_id, delay_table, now)
    previous_status = pointer.get("status")
    last_seen = _parse_time(pointer.get("last_seen"))
    open_delay = _pointer_open_delay(pointer)

    _upsert(service, STATE_TABLE, {
        "PartitionKey": line_id,
        "RowKey": f"status_{_epoch(now)}",
        "previous_status": status,  # Historic name: holds the status at this poll.
        "timestamp": now.isoformat(),
        "severity": severity,
        "reason": reason,
    })

    if last_seen is None or now - last_seen > MAX_POLL_GAP:
        # Polling paused (overnight, weekend or outage): the real end time is unknown.
        if open_delay and last_seen is not None:
            _close_delay(service, line_id, delay_table, open_delay, last_seen + POLL_INTERVAL, NOT_OBSERVED, True)
        open_delay = None
        previous_status = None

    if open_delay and status != previous_status:
        _close_delay(service, line_id, delay_table, open_delay, now, status, False)
        open_delay = None

    if status in DELAY_STATUSES and open_delay is None:
        open_delay = _start_delay(service, line_id, delay_table, line_status, status, reason, now)

    latest = {
        "PartitionKey": LATEST_PARTITION,
        "RowKey": line_id,
        "status": status,
        "severity": severity,
        "last_seen": now.isoformat(),
    }
    if open_delay:
        latest.update(
            open_delay_pk=open_delay[0],
            open_delay_rk=open_delay[1],
            open_delay_start=open_delay[2].isoformat(),
        )
    _upsert(service, LATEST_TABLE, latest, mode=UpdateMode.REPLACE)


def _start_delay(service, line_id, delay_table, line_status, status, reason, now):
    affected_stops = line_status.get("affectedStops") or []
    entity = {
        "PartitionKey": now.strftime("%Y-%m-%d"),
        "RowKey": f"{line_id}_{_epoch(now)}",
        "timestamp": now.isoformat(),
        "start_time": now.isoformat(),
        "severity": status,
        "description": status,
        "reason": reason,
        "affected_stops": json.dumps([stop.get("name") for stop in affected_stops]),
    }
    _upsert(service, delay_table, entity)
    logging.info(f"{line_id}: delay started: {status} - {reason}")
    return entity["PartitionKey"], entity["RowKey"], now


def _close_delay(service, line_id, delay_table, open_delay, end, ended_by, estimated) -> None:
    partition_key, row_key, start = open_delay
    duration = max(0, round((end - start).total_seconds() / 60))
    try:
        service.get_table_client(delay_table).update_entity({
            "PartitionKey": partition_key,
            "RowKey": row_key,
            "end_time": end.isoformat(),
            "duration_minutes": duration,
            "ended_by": ended_by,
            "end_estimated": estimated,
        }, mode=UpdateMode.MERGE)
    except ResourceNotFoundError:
        logging.warning(f"{line_id}: open delay {partition_key}/{row_key} not found; end not recorded")
        return
    logging.info(f"{line_id}: delay ended after {duration} min ({ended_by})")


def _bootstrap_pointer(service, line_id, delay_table, now) -> dict:
    """Rebuild the TFLLatest pointer from recent history (first run, or pointer table lost)."""
    since = _epoch(now - BOOTSTRAP_LOOKBACK)
    rows = _query(
        service,
        STATE_TABLE,
        f"PartitionKey eq '{line_id}' and RowKey ge 'status_{since}'",
        select=["RowKey", "previous_status", "timestamp"],
    )
    latest = max(rows, key=lambda r: r["RowKey"], default=None)
    if latest is None:
        return {}

    pointer = {"status": latest.get("previous_status"), "last_seen": latest.get("timestamp")}
    last_seen = _parse_time(pointer["last_seen"])
    if pointer["status"] not in DELAY_STATUSES or last_seen is None:
        return pointer

    candidates = [
        r for r in _query(
            service,
            delay_table,
            f"PartitionKey ge '{(last_seen - timedelta(days=1)):%Y-%m-%d}'",
            select=["PartitionKey", "RowKey", "start_time", "end_time"],
        )
        if r["RowKey"].startswith(f"{line_id}_") and r.get("start_time") and not r.get("end_time")
    ]
    if candidates:
        row = max(candidates, key=lambda r: r["start_time"])
        pointer.update(
            open_delay_pk=row["PartitionKey"],
            open_delay_rk=row["RowKey"],
            open_delay_start=row["start_time"],
        )
    return pointer


def _pointer_open_delay(pointer):
    if pointer.get("open_delay_rk") and pointer.get("open_delay_start"):
        return pointer["open_delay_pk"], pointer["open_delay_rk"], _parse_time(pointer["open_delay_start"])
    return None


def _query(service, table_name, query_filter, select=None) -> list:
    try:
        return list(service.get_table_client(table_name).query_entities(query_filter=query_filter, select=select))
    except ResourceNotFoundError:
        return []


def _upsert(service, table_name, entity, mode=UpdateMode.MERGE) -> None:
    client = service.get_table_client(table_name)
    try:
        client.upsert_entity(entity, mode=mode)
    except ResourceNotFoundError:
        service.create_table_if_not_exists(table_name)
        client.upsert_entity(entity, mode=mode)


def _parse_time(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    return parsed.astimezone(timezone.utc).replace(tzinfo=None) if parsed.tzinfo else parsed


def _epoch(naive_utc: datetime) -> int:
    return int(naive_utc.replace(tzinfo=timezone.utc).timestamp())
