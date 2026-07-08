"""Incremental loads with a high watermark + late-data overlap window.

Full reloads don't scale; naive `WHERE updated_at > last_run` silently
drops rows that commit late with earlier timestamps. The production shape:

    watermark = last successful max(updated_at)   (persisted state)
    extract   = rows WHERE updated_at > watermark - OVERLAP
    merge     = upsert by key (the overlap re-reads a safety margin,
                idempotent merge makes the re-read harmless)
    advance   = watermark := max(updated_at) seen this run
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

OVERLAP = timedelta(minutes=10)  # how late a commit may be and still be caught
EPOCH = "1970-01-01T00:00:00"


def read_watermark(state_file: Path) -> datetime:
    if state_file.is_file():
        return datetime.fromisoformat(json.loads(state_file.read_text())["watermark"])
    return datetime.fromisoformat(EPOCH)


def write_watermark(state_file: Path, watermark: datetime) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps({"watermark": watermark.isoformat()}), encoding="utf-8")


def incremental_sync(
    con: duckdb.DuckDBPyConnection, state_file: Path, overlap: timedelta = OVERLAP
) -> dict[str, int]:
    """Pull source rows past (watermark - overlap) and MERGE into target.

    The merge (delete-then-insert by key) makes overlap re-reads idempotent:
    a row extracted twice simply overwrites itself.
    """
    watermark = read_watermark(state_file)
    cutoff = (watermark - overlap).isoformat(sep=" ")

    con.execute(
        "CREATE TEMP TABLE batch AS SELECT * FROM source_rows WHERE updated_at > ?", [cutoff]
    )
    n = con.execute("SELECT COUNT(*) FROM batch").fetchone()[0]
    if n:
        con.execute("DELETE FROM target_rows WHERE id IN (SELECT id FROM batch)")
        con.execute("INSERT INTO target_rows SELECT * FROM batch")
        new_wm = con.execute("SELECT MAX(updated_at) FROM batch").fetchone()[0]
        write_watermark(state_file, new_wm)
    con.execute("DROP TABLE batch")
    return {"extracted": int(n)}


def setup_demo(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
        CREATE TABLE source_rows (id INT, payload VARCHAR, updated_at TIMESTAMP);
        CREATE TABLE target_rows (id INT, payload VARCHAR, updated_at TIMESTAMP);
        INSERT INTO source_rows VALUES
            (1, 'a', '2026-06-01 10:00:00'), (2, 'b', '2026-06-01 10:05:00'),
            (3, 'c', '2026-06-01 10:10:00');
    """)
