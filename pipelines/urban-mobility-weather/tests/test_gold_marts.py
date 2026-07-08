"""Gold contract: joins, conservation, determinism, and the metrics report."""

import csv
from datetime import date

RUN_DATE = date(2026, 6, 4)


def _read_csv(path):
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_daily_mart_has_one_row_per_fixture_day(modules, built_lake):
    gold = modules["utils"].layer_dir(built_lake, "gold")
    rows = _read_csv(gold / "daily_mobility_weather.csv")
    assert [r["date"] for r in rows] == ["2026-06-01", "2026-06-02", "2026-06-03"]


def test_trip_totals_are_conserved_from_silver_to_gold(modules, built_lake):
    gold = modules["utils"].layer_dir(built_lake, "gold")
    rows = _read_csv(gold / "daily_mobility_weather.csv")
    assert sum(int(r["trips"]) for r in rows) == 114  # every silver row counted once


def test_the_rainy_day_story_shows_in_the_data(modules, built_lake):
    gold = modules["utils"].layer_dir(built_lake, "gold")
    by_date = {r["date"]: r for r in _read_csv(gold / "daily_mobility_weather.csv")}
    rainy, sunny = by_date["2026-06-02"], by_date["2026-06-01"]
    assert float(rainy["total_precip_mm"]) > 5
    assert float(sunny["total_precip_mm"]) == 0.0
    assert int(rainy["trips"]) < int(sunny["trips"])  # rain dents ridership


def test_station_performance_covers_all_stations_ordered(modules, built_lake):
    gold = modules["utils"].layer_dir(built_lake, "gold")
    rows = _read_csv(gold / "station_performance.csv")
    assert {r["station_id"] for r in rows} == {f"S00{i}" for i in range(1, 8)}
    departures = [int(r["departures"]) for r in rows]
    assert departures == sorted(departures, reverse=True)
    assert sum(departures) == 114


def test_gold_metrics_report_correlations(modules, built_lake):
    metrics = modules["gold_marts"].run(built_lake, RUN_DATE)
    assert metrics["gold_days"] == 3
    assert metrics["trips_vs_temp_corr"] > 0.5  # warmth lifts ridership
    assert metrics["trips_vs_precip_corr"] < -0.5  # rain dents it
    report = modules["utils"].layer_dir(built_lake, "reports") / "pipeline_metrics.md"
    assert "Correlation trips ↔ temperature" in report.read_text(encoding="utf-8")


def test_gold_rebuild_is_deterministic_byte_for_byte(modules, built_lake):
    gold = modules["utils"].layer_dir(built_lake, "gold")
    daily = gold / "daily_mobility_weather.csv"
    before = daily.read_bytes()
    modules["gold_marts"].run(built_lake, RUN_DATE)
    assert daily.read_bytes() == before
