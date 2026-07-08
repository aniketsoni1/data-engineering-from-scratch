"""Silver contract: dedup, validity filters, event-date partitioning."""

from datetime import date

import duckdb

RUN_DATE = date(2026, 6, 4)


def _silver_trips(modules, cfg):
    glob = f"{(modules['utils'].layer_dir(cfg, 'silver') / 'trips').as_posix()}/*/*.parquet"
    return duckdb.connect(":memory:"), glob


def test_cleaning_policy_drops_exactly_the_planted_dirt(modules, tmp_config):
    modules["bronze_ingest"].run(tmp_config, RUN_DATE, live=False)
    metrics = modules["silver_transform"].run(tmp_config, RUN_DATE)
    # 117 raw = 114 good + 2 duplicates + 1 negative duration
    assert metrics == {
        "trip_rows_raw": 117,
        "trip_rows_silver": 114,
        "trip_rows_dropped": 3,
        "weather_rows": 72,
    }


def test_ride_ids_are_unique_after_dedup(modules, built_lake):
    con, glob = _silver_trips(modules, built_lake)
    n, distinct = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT ride_id) "
        f"FROM read_parquet('{glob}', hive_partitioning = true)"
    ).fetchone()
    assert n == distinct == 114


def test_durations_are_all_within_policy_bounds(modules, built_lake):
    con, glob = _silver_trips(modules, built_lake)
    lo, hi = con.execute(
        f"SELECT MIN(duration_min), MAX(duration_min) "
        f"FROM read_parquet('{glob}', hive_partitioning = true)"
    ).fetchone()
    assert lo >= 1 and hi <= 720


def test_trips_partitioned_by_event_date_not_ingest_date(modules, built_lake):
    silver = modules["utils"].layer_dir(built_lake, "silver")
    partitions = sorted(p.name for p in (silver / "trips").iterdir() if p.is_dir())
    assert partitions == [
        "trip_date=2026-06-01",
        "trip_date=2026-06-02",
        "trip_date=2026-06-03",
    ]


def test_weather_unnested_to_72_typed_hourly_rows(modules, built_lake):
    silver = modules["utils"].layer_dir(built_lake, "silver")
    glob = f"{(silver / 'weather').as_posix()}/*/*.parquet"
    with duckdb.connect(":memory:") as con:
        n, cols = (
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{glob}', hive_partitioning=true)"
            ).fetchone()[0],
            [
                d[0]
                for d in con.execute(
                    f"SELECT * FROM read_parquet('{glob}', hive_partitioning=true) LIMIT 0"
                ).description
            ],
        )
    assert n == 72
    assert cols == [
        "observed_at",
        "temperature_c",
        "precipitation_mm",
        "wind_speed_kmh",
        "weather_date",
    ]


def test_silver_rebuild_never_mutates_bronze(modules, built_lake):
    bronze = modules["utils"].layer_dir(built_lake, "bronze")
    fingerprint = {
        p.as_posix(): modules["utils"].sha256_bytes(p.read_bytes())
        for p in sorted(bronze.rglob("*"))
        if p.is_file()
    }
    modules["silver_transform"].run(built_lake, RUN_DATE)  # rebuild
    after = {
        p.as_posix(): modules["utils"].sha256_bytes(p.read_bytes())
        for p in sorted(bronze.rglob("*"))
        if p.is_file()
    }
    assert after == fingerprint
