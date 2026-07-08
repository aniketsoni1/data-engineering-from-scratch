"""Gold: two marts + the metrics report. Named for the questions they answer.

* daily_mobility_weather.csv — one row per day: trip volume/duration vs
  temperature/rain/wind. THE join this pipeline exists to produce.
* station_performance.csv — departures, duration profile, busiest day
  per start station.
* reports/pipeline_metrics.md — run metrics incl. the correlation between
  daily trips and weather (the narrative payoff: rain dents ridership).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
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

DAILY_SQL = """
    WITH trips AS (
        SELECT trip_date, COUNT(*) AS trips,
               ROUND(AVG(duration_min), 1)                       AS avg_duration_min,
               COUNT(DISTINCT start_station_id)                  AS active_stations
        FROM read_parquet('{trips}', hive_partitioning = true)
        GROUP BY trip_date
    ),
    weather AS (
        SELECT weather_date,
               ROUND(AVG(temperature_c), 1)                      AS avg_temp_c,
               ROUND(SUM(precipitation_mm), 1)                   AS total_precip_mm,
               ROUND(MAX(wind_speed_kmh), 1)                     AS max_wind_kmh
        FROM read_parquet('{weather}', hive_partitioning = true)
        GROUP BY weather_date
    )
    SELECT t.trip_date AS date, t.trips, t.avg_duration_min, t.active_stations,
           w.avg_temp_c, w.total_precip_mm, w.max_wind_kmh
    FROM trips t
    JOIN weather w ON t.trip_date = w.weather_date
    ORDER BY t.trip_date
"""

STATION_SQL = """
    SELECT
        start_station_id                                         AS station_id,
        COUNT(*)                                                 AS departures,
        ROUND(AVG(duration_min), 1)                              AS avg_duration_min,
        MAX(duration_min)                                        AS longest_trip_min,
        (SELECT s2.trip_date FROM read_parquet('{trips}', hive_partitioning = true) s2
         WHERE s2.start_station_id = s.start_station_id
         GROUP BY s2.trip_date ORDER BY COUNT(*) DESC, s2.trip_date LIMIT 1) AS busiest_day
    FROM read_parquet('{trips}', hive_partitioning = true) s
    GROUP BY start_station_id
    ORDER BY departures DESC, station_id
"""

CORRELATION_SQL = """
    WITH daily AS ({daily})
    SELECT ROUND(CORR(trips, avg_temp_c), 3)      AS trips_vs_temp,
           ROUND(CORR(trips, total_precip_mm), 3) AS trips_vs_precip
    FROM daily
"""


def run(config: dict[str, Any], run_date: date) -> dict[str, Any]:
    silver = utils.layer_dir(config, "silver")
    gold = utils.layer_dir(config, "gold")
    reports = utils.layer_dir(config, "reports")
    gold.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)

    trips_glob = f"{(silver / 'trips').as_posix()}/*/*.parquet"
    weather_glob = f"{(silver / 'weather').as_posix()}/*/*.parquet"
    daily_sql = DAILY_SQL.format(trips=trips_glob, weather=weather_glob)

    with duckdb.connect(":memory:") as con:
        con.execute(
            f"COPY ({daily_sql}) TO '{(gold / 'daily_mobility_weather.csv').as_posix()}' (HEADER)"
        )
        con.execute(
            f"COPY ({STATION_SQL.format(trips=trips_glob)}) "
            f"TO '{(gold / 'station_performance.csv').as_posix()}' (HEADER)"
        )
        n_days = con.execute(f"SELECT COUNT(*) FROM ({daily_sql})").fetchone()[0]
        corr = con.execute(CORRELATION_SQL.format(daily=daily_sql)).fetchone()
        daily_rows = con.execute(f"SELECT * FROM ({daily_sql})").fetchall()

    _write_metrics_report(reports, run_date, n_days, corr, daily_rows)
    return {
        "gold_days": int(n_days),
        "trips_vs_temp_corr": corr[0],
        "trips_vs_precip_corr": corr[1],
    }


def _write_metrics_report(
    reports: Path, run_date: date, n_days: int, corr: tuple, daily_rows: list[tuple]
) -> None:
    lines = [
        "# Pipeline Metrics — urban-mobility-weather",
        "",
        f"*Run date: {run_date} — {n_days} day(s) in the gold layer.*",
        "",
        "| date | trips | avg duration (min) | avg temp (°C) | precip (mm) |",
        "|---|---|---|---|---|",
    ]
    for row in daily_rows:
        lines.append(f"| {row[0]} | {row[1]} | {row[2]} | {row[4]} | {row[5]} |")
    lines += [
        "",
        f"**Correlation trips ↔ temperature:** {corr[0]}",
        f"**Correlation trips ↔ precipitation:** {corr[1]}",
        "",
        "_Rain dents ridership; warmth lifts it. The gold mart quantifies by how much._",
    ]
    (reports / "pipeline_metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
