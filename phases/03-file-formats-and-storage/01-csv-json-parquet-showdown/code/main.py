"""Format showdown: one dataset through CSV, JSONL, Parquet — measured.

The punchline is `summarize()`: the SAME DuckDB query against all three
formats must return the SAME answer. Format migrations are proven with
parity checks, not vibes.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "events.csv"

#: Explicit schema at the storage boundary — no type guessing (lesson 01-01!).
EVENTS_SCHEMA = pa.schema(
    [
        ("event_ts", pa.timestamp("s")),
        ("user_id", pa.int32()),
        ("event_type", pa.string()),
        ("value", pa.float64()),
    ]
)

SUMMARY_SQL = """
    SELECT
        COUNT(*)                       AS rows,
        COUNT(DISTINCT user_id)        AS distinct_users,
        ROUND(SUM(value), 2)           AS total_value
    FROM {source}
"""


@dataclass(frozen=True)
class FormatStat:
    fmt: str
    path: Path
    size_bytes: int

    def ratio_vs(self, baseline: FormatStat) -> float:
        return self.size_bytes / baseline.size_bytes


def load_events(csv_path: Path = SAMPLE_CSV) -> pa.Table:
    """Read the CSV with the declared schema (timestamps arrive as epoch seconds)."""
    raw = pacsv.read_csv(
        csv_path,
        convert_options=pacsv.ConvertOptions(
            column_types={"user_id": pa.int32(), "value": pa.float64()}
        ),
    )
    ts = raw.column("event_ts").cast(pa.timestamp("s"))
    table = raw.set_column(raw.schema.get_field_index("event_ts"), "event_ts", ts)
    return table.cast(EVENTS_SCHEMA)


def write_jsonl(table: pa.Table, path: Path) -> Path:
    """Row-oriented JSON Lines: every record repeats every key (feel the tax)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for record in table.to_pylist():
            record["event_ts"] = record["event_ts"].isoformat()
            fh.write(json.dumps(record, separators=(",", ":")) + "\n")
    return path


def write_parquet(table: pa.Table, path: Path) -> Path:
    """Columnar with zstd + dictionary encoding — the analytics default."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path, compression="zstd", use_dictionary=True)
    return path


def convert_all(csv_path: Path, outdir: Path) -> dict[str, Path]:
    """CSV → {csv, jsonl, parquet} paths (csv is passed through untouched)."""
    table = load_events(csv_path)
    return {
        "csv": csv_path,
        "jsonl": write_jsonl(table, outdir / "events.jsonl"),
        "parquet": write_parquet(table, outdir / "events.parquet"),
    }


def size_report(paths: dict[str, Path]) -> list[FormatStat]:
    return [FormatStat(fmt, p, p.stat().st_size) for fmt, p in paths.items()]


def summarize(path: Path, fmt: str) -> tuple[int, int, float]:
    """One engine (DuckDB), three formats, one query — answers must match."""
    reader = {
        "csv": "read_csv_auto('{p}', header = true)",
        "jsonl": "read_json_auto('{p}')",
        "parquet": "read_parquet('{p}')",
    }[fmt].format(p=path.as_posix())
    with duckdb.connect(":memory:") as con:
        row = con.execute(SUMMARY_SQL.format(source=reader)).fetchone()
    return int(row[0]), int(row[1]), float(row[2])


def parquet_anatomy(path: Path) -> dict[str, object]:
    """Expose the metadata that makes Parquet fast: row groups, compression, stats."""
    meta = pq.ParquetFile(path).metadata
    col0 = meta.row_group(0).column(0)
    return {
        "num_rows": meta.num_rows,
        "num_row_groups": meta.num_row_groups,
        "num_columns": meta.num_columns,
        "compression": col0.compression,
        "has_column_stats": col0.statistics is not None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--outdir", type=Path, default=Path(__file__).parent / "_workdir")
    args = parser.parse_args()

    paths = convert_all(args.input, args.outdir)
    stats = size_report(paths)
    baseline = next(s for s in stats if s.fmt == "csv")
    print(f"{'format':<8}{'bytes':>10}   vs csv")
    for s in stats:
        print(f"{s.fmt:<8}{s.size_bytes:>10,}   {s.ratio_vs(baseline):5.2f}x")

    answers = {fmt: summarize(p, fmt) for fmt, p in paths.items()}
    parity = len(set(answers.values())) == 1
    print(f"summary parity across formats: {'OK' if parity else 'BROKEN — ' + str(answers)}")
    print(f"parquet anatomy: {parquet_anatomy(paths['parquet'])}")
    return 0 if parity else 1


if __name__ == "__main__":
    raise SystemExit(main())
