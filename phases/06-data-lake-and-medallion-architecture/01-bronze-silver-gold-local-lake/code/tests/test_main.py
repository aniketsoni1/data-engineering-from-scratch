"""Medallion tests: layer contracts, dedup, immutability, rebuildability."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_06_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_bronze_lands_every_record_verbatim(tmp_path):
    n = main.bronze_ingest(main.SAMPLE_NDJSON, tmp_path, "2026-03-02")
    assert n == 14  # all records, including the null-temperature one
    landed = tmp_path / "bronze" / "sensor_readings" / "ingest_date=2026-03-02" / "part-000.ndjson"
    assert landed.read_text(encoding="utf-8") == main.SAMPLE_NDJSON.read_text(encoding="utf-8")


def test_silver_dedupes_and_drops_untyped_rows(tmp_path):
    metrics = main.run(lake=tmp_path)
    # 14 bronze: 2 are exact-key duplicates (later fetch wins), 1 has null temp.
    assert metrics["bronze_records"] == 14
    assert metrics["silver_rows"] == 11
    assert metrics["dedup_dropped"] == 3


def test_silver_is_hive_partitioned_by_event_date(tmp_path):
    main.run(lake=tmp_path)
    partitions = sorted(
        p.name for p in (tmp_path / "silver" / "sensor_readings").iterdir() if p.is_dir()
    )
    assert partitions == ["reading_date=2026-03-01", "reading_date=2026-03-02"]


def test_duplicate_resolution_keeps_latest_fetch(tmp_path):
    main.run(lake=tmp_path)
    import duckdb

    glob = (tmp_path / "silver" / "sensor_readings" / "*" / "*.parquet").as_posix()
    temp = (
        duckdb.connect(":memory:")
        .execute(
            "SELECT temperature_c FROM read_parquet(?, hive_partitioning=true) "
            "WHERE sensor_id='S-101' AND reading_ts = TIMESTAMP '2026-03-01 08:00:00'",
            [glob],
        )
        .fetchone()[0]
    )
    assert temp == 21.7  # corrected value from the later fetch, not 99.9


def test_gold_matches_committed_contract(tmp_path):
    metrics = main.run(lake=tmp_path)
    actual = Path(metrics["gold_mart"]).read_text(encoding="utf-8")
    expected = (DATA / "expected" / "daily_sensor_climate.csv").read_text(encoding="utf-8")
    assert actual == expected


def test_rebuilding_silver_and_gold_never_touches_bronze(tmp_path):
    main.run(lake=tmp_path)
    before = main.lake_fingerprint(tmp_path / "bronze")
    main.build_silver(tmp_path)  # rebuild downstream layers twice more
    main.build_gold(tmp_path)
    main.build_silver(tmp_path)
    assert main.lake_fingerprint(tmp_path / "bronze") == before


def test_full_rerun_is_idempotent_on_gold(tmp_path):
    first = main.run(lake=tmp_path)
    gold_before = Path(first["gold_mart"]).read_bytes()
    second = main.run(lake=tmp_path)
    assert Path(second["gold_mart"]).read_bytes() == gold_before
