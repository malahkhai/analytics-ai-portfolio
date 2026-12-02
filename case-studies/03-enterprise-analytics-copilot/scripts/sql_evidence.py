
"""Retrieve verified SQL evidence for the Analytics Copilot."""

import json
from pathlib import Path
import subprocess
import sys
from threading import Lock

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "processed" / "olist_analytics.duckdb"
QUERY = ROOT / "sql" / "acquisition_performance.sql"
BUILD_LOCK = Lock()


def _ensure_database() -> None:
    """Build the ignored local database from bundled source CSVs when needed."""
    if DATABASE.is_file():
        return

    with BUILD_LOCK:
        if DATABASE.is_file():
            return

        builder = ROOT / "scripts" / "build_analytics.py"
        if not builder.is_file():
            raise FileNotFoundError(f"Analytics builder missing: {builder}")

        subprocess.run(
            [sys.executable, str(builder)],
            cwd=ROOT,
            check=True,
        )

        if not DATABASE.is_file():
            raise RuntimeError("Analytics database build completed without output")


def get_acquisition_evidence() -> str:
    """Execute the approved acquisition performance query."""

    _ensure_database()

    query = QUERY.read_text(encoding="utf-8")

    con = duckdb.connect(str(DATABASE), read_only=True)
    try:
        result = con.execute(query)
        columns = [item[0] for item in result.description]
        records = [
            dict(zip(columns, row))
            for row in result.fetchall()
        ]
    finally:
        con.close()

    return json.dumps(
        {
            "source": "sql/acquisition_performance.sql",
            "data_type": "Historical Olist acquisition analysis",
            "currency": "BRL",
            "rows": records,
        },
        indent=2,
        default=str,
    )


if __name__ == "__main__":
    print(get_acquisition_evidence())
