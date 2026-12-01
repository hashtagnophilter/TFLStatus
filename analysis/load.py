"""Read a raw export written by export_tfl_data.py and describe its provenance."""

import hashlib
import json
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT_ROOT = ROOT / ".analysis-data"
OUTPUT = ROOT / "analysis" / "output"
LINES = ("metropolitan", "bakerloo", "circle", "hammersmith-city")
STATE = "TFLState"


def latest_export(root=EXPORT_ROOT):
    exports = sorted(p for p in Path(root).glob("tfl_status_export_*") if p.is_dir())
    if not exports:
        raise FileNotFoundError(f"No export directory found under {root}")
    return exports[-1]


def load_export(export_dir):
    """Return (manifest, {table_key: [entity, ...]}) exactly as exported."""
    export_dir = Path(export_dir)
    manifest = json.loads((export_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("missingTables"):
        raise ValueError(f"Export is incomplete: {manifest['missingTables']}")
    tables = {}
    for key, info in manifest["tables"].items():
        rows = json.loads((export_dir / info["json"]).read_text(encoding="utf-8"))
        if len(rows) != info["entityCount"]:
            raise ValueError(f"{key}: file has {len(rows)} rows, manifest says {info['entityCount']}")
        tables[key] = rows
    return manifest, tables


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def source_hashes(root=ROOT):
    """Hash the analysis sources and dependency manifests, including uncommitted files."""
    root = Path(root)
    paths = sorted((root / "analysis").glob("*.py"))
    paths += [root / "requirements.txt", root / "analysis" / "requirements-analysis.txt"]
    reviewed_fixture = root / "tests" / "fixtures" / "met_sections_gold.csv"
    if reviewed_fixture.exists():
        paths.append(reviewed_fixture)
    return {str(path.relative_to(root)): sha256(path) for path in paths}


def provenance(export_dir, manifest):
    """Facts needed to reproduce a run: code revision, environment and input hashes."""
    def git(*args):
        result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
        return result.stdout.strip()

    def installed_version(package):
        try:
            return version(package)
        except PackageNotFoundError:
            return None

    export_dir = Path(export_dir)
    return {
        "python": sys.version.split()[0],
        "gitRevision": git("rev-parse", "HEAD"),
        "gitDirty": bool(git("status", "--porcelain")),
        "sourceFiles": source_hashes(),
        "packageVersions": {name: installed_version(name)
                            for name in ("numpy", "pandas", "scipy", "statsmodels", "patsy", "tzdata")},
        "exportDir": export_dir.name,
        "tables": {key: info["tableName"] for key, info in manifest["tables"].items()},
        "files": {info["json"]: sha256(export_dir / info["json"])
                  for info in manifest["tables"].values()},
    }
