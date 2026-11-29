import os
from datetime import datetime, timedelta, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import UpdateMode

LINE_IDS = ("metropolitan", "bakerloo", "hammersmith-city", "circle")
SEVERITY_CODES = {
    "Good Service": 10,
    "Minor Delays": 9,
    "Severe Delays": 6,
    "Part Closure": 5,
    "Part Suspended": 3,
    "Suspended": 2,
    "Service Closed": 20,
}
TEST_ENV = {"STORAGE_CONNECTION_STRING": "x" * 60, "TABLE_NAME": "MetLineDelays"}


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def naive(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def tfl_payload(statuses=None):
    statuses = {line: "Good Service" for line in LINE_IDS} | (statuses or {})
    return [
        {
            "id": line,
            "lineStatuses": [{
                "statusSeverityDescription": status,
                "statusSeverity": SEVERITY_CODES.get(status, 0),
                "reason": "" if status == "Good Service" else f"{line}: {status}",
                "affectedStops": [{"name": "Baker Street"}] if status != "Good Service" else [],
            }],
        }
        for line, status in statuses.items()
    ]


def _matches(row, query_filter):
    for clause in query_filter.split(" and "):
        field, op, value = clause.split(" ", 2)
        actual, value = row.get(field), value.strip("'")
        if actual is None or (op == "eq" and actual != value) or (op == "ge" and actual < value):
            return False
    return True


class FakeTableClient:
    def __init__(self, service, name):
        self.service = service
        self.name = name
        self.queries = []

    def _rows(self):
        if self.name in self.service.failing:
            raise RuntimeError(f"{self.name} unavailable")
        if self.name not in self.service.tables:
            raise ResourceNotFoundError("TableNotFound")
        return self.service.tables[self.name]

    def upsert_entity(self, entity, mode=UpdateMode.MERGE):
        rows = self._rows()
        key = (entity["PartitionKey"], entity["RowKey"])
        values = {k: v for k, v in entity.items() if v is not None}
        if mode == UpdateMode.MERGE and key in rows:
            rows[key].update(values)
        else:
            rows[key] = values

    def update_entity(self, entity, mode=UpdateMode.MERGE):
        rows = self._rows()
        key = (entity["PartitionKey"], entity["RowKey"])
        if key not in rows:
            raise ResourceNotFoundError("ResourceNotFound")
        rows[key].update({k: v for k, v in entity.items() if v is not None})

    def query_entities(self, query_filter, select=None):
        self.queries.append(query_filter)
        return [dict(r) for r in self._rows().values() if _matches(r, query_filter)]


class FakeTableService:
    """In-memory stand-in for TableServiceClient covering the calls function_app makes."""

    def __init__(self, tables=()):
        self.tables = {name: {} for name in tables}
        self.clients = {}
        self.failing = set()

    def get_table_client(self, name):
        return self.clients.setdefault(name, FakeTableClient(self, name))

    def create_table_if_not_exists(self, name):
        self.tables.setdefault(name, {})

    def rows(self, name):
        return list(self.tables.get(name, {}).values())

    def add(self, name, entity):
        self.create_table_if_not_exists(name)
        self.tables[name][(entity["PartitionKey"], entity["RowKey"])] = dict(entity)


def env():
    return dict(os.environ, **TEST_ENV)


def minutes(n):
    return timedelta(minutes=n)
