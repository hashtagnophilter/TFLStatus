#!/usr/bin/env python3
"""Export the complete TfL Azure Table Storage dataset."""

import argparse
import csv
import json
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from azure.data.tables import TableServiceClient


def get_connection_string():
    """Resolve the storage connection string from the environment or local settings."""
    connection_string = os.environ.get("STORAGE_CONNECTION_STRING", "").strip()
    if not connection_string:
        try:
            with open("local.settings.json", "r", encoding="utf-8") as settings_file:
                settings = json.load(settings_file)
            connection_string = settings.get("Values", {}).get("STORAGE_CONNECTION_STRING", "").strip()
        except FileNotFoundError:
            pass

    if connection_string:
        if "AccountName=" not in connection_string:
            raise ValueError(
                "STORAGE_CONNECTION_STRING is missing required Azure storage account details "
                "(AccountName and AccountKey)"
            )
        if connection_string:
            return connection_string

    raise ValueError("Set STORAGE_CONNECTION_STRING env var or provide local.settings.json")


def serializable_value(value):
    """Convert Azure entity values to JSON-compatible values."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (dict, list, tuple)):
        return json.loads(json.dumps(value, default=serializable_value))
    return str(value)


def serializable_entity(entity):
    return {key: serializable_value(value) for key, value in dict(entity).items()}


def csv_value(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def write_csv(path, entities):
    fieldnames = sorted(
        {key for entity in entities for key in entity.keys()},
        key=lambda key: ("0" if key in {"PartitionKey", "RowKey"} else "1") + key,
    )
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for entity in entities:
            writer.writerow({key: csv_value(entity.get(key)) for key in fieldnames})


def table_names(metropolitan_table=None):
    return {
        "TFLState": "TFLState",
        "metropolitan": metropolitan_table or os.environ.get("TABLE_NAME", "MetropolitanLineDelays"),
        "bakerloo": "BakLineDelays",
        "hammersmith-city": "HCDelays",
        "circle": "CircleDelays",
    }


def export_dataset(connection_string, output_dir, metropolitan_table=None):
    service = TableServiceClient.from_connection_string(connection_string)
    output_dir = Path(output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "tables": {},
        "totalEntities": 0,
        "missingTables": [],
    }

    for line_name, table_name in table_names(metropolitan_table).items():
        try:
            entities = [
                serializable_entity(entity)
                for entity in service.get_table_client(table_name).list_entities()
            ]
        except Exception as exc:
            manifest["missingTables"].append({"name": table_name, "error": type(exc).__name__})
            continue

        manifest["tables"][line_name] = {
            "tableName": table_name,
            "entityCount": len(entities),
        }
        manifest["totalEntities"] += len(entities)

        json_path = output_dir / f"{line_name}.json"
        with json_path.open("w", encoding="utf-8") as json_file:
            json.dump(entities, json_file, indent=2, ensure_ascii=False)

        csv_path = output_dir / f"{line_name}.csv"
        write_csv(csv_path, entities)
        manifest["tables"][line_name]["json"] = json_path.name
        manifest["tables"][line_name]["csv"] = csv_path.name

    return manifest


def create_archive(output_dir, archive_path):
    with ZipFile(archive_path, "ZIP_DEFLATED") as archive:
        for path in sorted(Path(output_dir).iterdir()):
            if path.is_file():
                archive.write(path, arcname=path.name)


def main():
    parser = argparse.ArgumentParser(description="Export complete TfL Azure Table Storage data")
    parser.add_argument(
        "--output",
        default=str(Path.home() / "Downloads"),
        help="Destination directory (default: ~/Downloads)",
    )
    parser.add_argument(
        "--metropolitan-table",
        default=None,
        help="Override the Metropolitan delay table name",
    )
    args = parser.parse_args()

    from datetime import datetime

    try:
        connection_string = get_connection_string()
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = Path(args.output).expanduser() / f"tfl_status_export_{timestamp}"
    manifest = export_dataset(
        connection_string,
        destination,
        metropolitan_table=args.metropolitan_table,
    )

    manifest_path = destination / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as manifest_file:
        json.dump(manifest, manifest_file, indent=2, ensure_ascii=False)

    archive_path = destination.parent / f"tfl_status_export_{timestamp}.zip"
    create_archive(destination, archive_path)

    print(f"Exported {manifest['totalEntities']} entities")
    for line_name, table in manifest["tables"].items():
        print(f"  {table['tableName']}: {table['entityCount']} entities")
    for missing in manifest["missingTables"]:
        print(f"  Missing: {missing['name']} ({missing['error']})")
    print(f"Files: {destination}")
    print(f"Archive: {archive_path}")

    if manifest["missingTables"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
