"""Silver: typed, deduplicated, conformed Parquet — rebuilt from bronze at will.

Cleaning policy (every drop is a WRITTEN decision, mirrored by quality rules):
* trips: dedup on ride_id (first write wins), duration must be 1..720 min,
  stations non-null. member_type is NOT filtered — unexpected values are a
  WARN-level quality finding, not silent data loss.
* weather: hourly arrays unnested into rows, typed, partitioned by date.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import duckdb


def _load_sibling(name: str):
    """Self-contained sibling import: works under pytest, scripts, direct runs."""
    import importlib.util
    import sys as _sys
    from pathlib import Path as _Path

    key = f"umw_{name}"
    if key in _sys.modules:
        return _sys.modules[key]
    spec = importlib.util.spec_from_file_location(
        key, _Path(__file__).resolve().parent / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    _sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


utils = _load_sibling("utils")

TRIPS_SQL = """
    SELECT
        ride_id,
        CAST(started_at AS TIMESTAMP)                       AS started_at,
        CAST(ended_at AS TIMESTAMP)                         AS ended_at,
        start_station_id,
        end_station_id,
        member_type,
        DATE_DIFF('minute', CAST(started_at AS TIMESTAMP),
                  CAST(ended_at AS TIMESTAMP))              AS duration_min,
        CAST(CAST(started_at AS TIMESTAMP) AS DATE)         AS trip_date
    FROM read_csv_auto('{glob}', header = true)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ride_id ORDER BY started_at) = 1
"""

WEATHER_SQL = """
    SELECT
        CAST(t.ts AS TIMESTAMP)                             AS observed_at,
        CAST(t.temp AS DOUBLE)                              AS temperature_c,
        CAST(t.precip AS DOUBLE)                            AS precipitation_mm,
        CAST(t.wind AS DOUBLE)                              AS wind_speed_kmh,
        CAST(CAST(t.ts AS TIMESTAMP) AS DATE)               AS weather_date
    FROM (
        SELECT UNNEST(hourly.time)             AS ts,
               UNNEST(hourly.temperature_2m)   AS temp,
               UNNEST(hourly.precipitation)    AS precip,
               UNNEST(hourly.wind_speed_10m)   AS wind
        FROM read_json_auto('{glob}')
    ) t
"""


def run(config: dict[str, Any], run_date: date) -> dict[str, int]:
    bronze = utils.layer_dir(config, "bronze")
    silver = utils.layer_dir(config, "silver")
    (silver / "trips").mkdir(parents=True, exist_ok=True)
    (silver / "weather").mkdir(parents=True, exist_ok=True)

    with duckdb.connect(":memory:") as con:
        # --- trips: dedup -> validate -> partition by event date ------------
        trips_glob = (bronze / "trips" / "*" / "bike_trips.csv").as_posix()
        con.execute(f"CREATE TEMP TABLE deduped AS {TRIPS_SQL.format(glob=trips_glob)}")
        raw = con.execute(
            "SELECT COUNT(*) FROM read_csv_auto(?, header = true)", [trips_glob]
        ).fetchone()[0]
        con.execute(
            f"""
            COPY (
                SELECT * FROM deduped
                WHERE duration_min BETWEEN 1 AND 720
                  AND start_station_id IS NOT NULL
                  AND end_station_id IS NOT NULL
            ) TO '{(silver / "trips").as_posix()}'
            (FORMAT PARQUET, PARTITION_BY (trip_date), OVERWRITE_OR_IGNORE true)
            """
        )
        kept = con.execute(
            "SELECT COUNT(*) FROM read_parquet(?, hive_partitioning = true)",
            [f"{(silver / 'trips').as_posix()}/*/*.parquet"],
        ).fetchone()[0]

        # --- weather: unnest -> type -> partition by date --------------------
        weather_glob = (bronze / "weather" / "*" / "open_meteo_hourly.json").as_posix()
        con.execute(
            f"""
            COPY ({WEATHER_SQL.format(glob=weather_glob)})
            TO '{(silver / "weather").as_posix()}'
            (FORMAT PARQUET, PARTITION_BY (weather_date), OVERWRITE_OR_IGNORE true)
            """
        )
        weather_rows = con.execute(
            "SELECT COUNT(*) FROM read_parquet(?, hive_partitioning = true)",
            [f"{(silver / 'weather').as_posix()}/*/*.parquet"],
        ).fetchone()[0]

    return {
        "trip_rows_raw": int(raw),
        "trip_rows_silver": int(kept),
        "trip_rows_dropped": int(raw - kept),
        "weather_rows": int(weather_rows),
    }
