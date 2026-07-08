"""A complete medallion lake on your laptop: bronze → silver → gold.

Layer contracts (the architecture in three sentences):

* **Bronze** — raw records exactly as received, wrapped in provenance
  envelopes, append-only, partitioned by ingest date. Never edited.
* **Silver** — typed, deduplicated, conformed Parquet, partitioned by
  EVENT date. Rebuilt from bronze at will (bronze is the recovery story).
* **Gold** — small, opinionated marts serving one question well.

Everything runs through DuckDB + Parquet with hive-style partitions —
the same shapes you will later meet as S3 + Athena/Spark/Snowflake.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import duckdb

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_NDJSON = LESSON_DIR / "data" / "sample" / "raw_readings.ndjson"

SILVER_SQL = """
    -- typed + deduplicated + conformed, partitioned by event date
    SELECT
        record.sensor_id                                        AS sensor_id,
        CAST(record.reading_ts AS TIMESTAMP)                    AS reading_ts,
        CAST(record.temperature_c AS DOUBLE)                    AS temperature_c,
        CAST(record.humidity_pct AS DOUBLE)                     AS humidity_pct,
        CAST(CAST(record.reading_ts AS TIMESTAMP) AS DATE)      AS reading_date
    FROM (
        SELECT record,
               ROW_NUMBER() OVER (
                   PARTITION BY record.sensor_id, record.reading_ts
                   ORDER BY fetched_at DESC          -- latest fetch wins
               ) AS rn
        FROM read_ndjson_auto('{bronze_glob}')
    )
    WHERE rn = 1
      AND record.temperature_c IS NOT NULL
"""

GOLD_SQL = """
    -- one mart, one question: daily climate per sensor
    SELECT
        reading_date,
        sensor_id,
        COUNT(*)                            AS n_readings,
        ROUND(AVG(temperature_c), 2)        AS avg_temp_c,
        ROUND(MIN(temperature_c), 2)        AS min_temp_c,
        ROUND(MAX(temperature_c), 2)        AS max_temp_c,
        ROUND(AVG(humidity_pct), 1)         AS avg_humidity_pct
    FROM read_parquet('{silver_glob}', hive_partitioning = true)
    GROUP BY reading_date, sensor_id
    ORDER BY reading_date, sensor_id
"""


def bronze_ingest(raw_ndjson: Path, lake: Path, ingest_date: str) -> int:
    """Land raw records verbatim under an ingest-date partition.

    Bronze rule: WRAP, never transform. Bad records land too — silver is
    where judgment happens, and judgment must be re-runnable.
    """
    target_dir = lake / "bronze" / "sensor_readings" / f"ingest_date={ingest_date}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "part-000.ndjson"
    lines = raw_ndjson.read_text(encoding="utf-8").strip().splitlines()
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines)


def build_silver(lake: Path) -> int:
    """Bronze → typed/deduped Parquet, hive-partitioned by reading_date."""
    bronze_glob = (lake / "bronze" / "sensor_readings" / "*" / "*.ndjson").as_posix()
    silver_dir = lake / "silver" / "sensor_readings"
    silver_dir.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(":memory:") as con:
        con.execute(
            f"COPY ({SILVER_SQL.format(bronze_glob=bronze_glob)}) "
            f"TO '{silver_dir.as_posix()}' "
            f"(FORMAT PARQUET, PARTITION_BY (reading_date), OVERWRITE_OR_IGNORE true)"
        )
        return con.execute(
            "SELECT COUNT(*) FROM read_parquet(?, hive_partitioning = true)",
            [f"{silver_dir.as_posix()}/*/*.parquet"],
        ).fetchone()[0]


def build_gold(lake: Path) -> Path:
    """Silver → one small, ordered mart (CSV so humans can read the result)."""
    silver_glob = (lake / "silver" / "sensor_readings" / "*" / "*.parquet").as_posix()
    gold_dir = lake / "gold"
    gold_dir.mkdir(parents=True, exist_ok=True)
    out = gold_dir / "daily_sensor_climate.csv"
    with duckdb.connect(":memory:") as con:
        con.execute(
            f"COPY ({GOLD_SQL.format(silver_glob=silver_glob)}) TO '{out.as_posix()}' (HEADER)"
        )
    return out


def lake_fingerprint(layer_dir: Path) -> str:
    """Hash of every file in a layer — used to PROVE bronze immutability."""
    h = hashlib.sha256()
    for f in sorted(layer_dir.rglob("*")):
        if f.is_file():
            h.update(f.relative_to(layer_dir).as_posix().encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def run(
    raw_ndjson: Path = SAMPLE_NDJSON, lake: Path | None = None, ingest_date: str = "2026-03-02"
) -> dict[str, object]:
    """Full medallion build; returns per-layer metrics."""
    lake = lake or (Path(__file__).resolve().parent / "_workdir" / "lake")
    n_bronze = bronze_ingest(raw_ndjson, lake, ingest_date)
    n_silver = build_silver(lake)
    gold_path = build_gold(lake)
    return {
        "bronze_records": n_bronze,
        "silver_rows": n_silver,
        "gold_mart": gold_path,
        "dedup_dropped": n_bronze - n_silver,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lake", type=Path, default=None)
    args = parser.parse_args()
    metrics = run(lake=args.lake)
    for k, v in metrics.items():
        print(f"{k:<16} {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
