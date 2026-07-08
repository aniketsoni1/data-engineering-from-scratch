"""Quality engine on the real lake: expected findings, sabotage, reports."""

import json


def test_only_the_planted_warn_fails_on_a_healthy_lake(modules, built_lake):
    results = modules["quality_checks"].run_all(built_lake)
    failed = [r for r in results if not r.passed]
    assert len(failed) == 1
    assert failed[0].name == "accepted_values(member_type)"  # the 'staff' rows
    assert failed[0].severity == "warn"
    assert not any(r.blocking for r in results)


def test_all_critical_rules_pass_on_a_healthy_lake(modules, built_lake):
    results = modules["quality_checks"].run_all(built_lake)
    critical = [r for r in results if r.severity == "critical"]
    assert len(critical) >= 10
    assert all(r.passed for r in critical)


def test_reports_are_written_and_consistent(modules, built_lake):
    results = modules["quality_checks"].run_all(built_lake)
    md, js = modules["quality_checks"].write_reports(built_lake, results)
    assert "Data Quality Report" in md.read_text(encoding="utf-8")
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["summary"]["total"] == len(results)
    assert payload["summary"]["critical_failures"] == 0
    assert payload["summary"]["passed"] == sum(r.passed for r in results)


def test_sabotaged_duplicate_ride_trips_the_unique_rule(modules, built_lake):
    import duckdb

    silver_trips = modules["utils"].layer_dir(built_lake, "silver") / "trips"
    victim = next(silver_trips.rglob("*.parquet"))
    with duckdb.connect(":memory:") as con:
        con.execute(f"CREATE TABLE t AS SELECT * FROM read_parquet('{victim.as_posix()}')")
        con.execute("INSERT INTO t SELECT * FROM t LIMIT 1")  # duplicate one row
        con.execute(f"COPY t TO '{victim.as_posix()}' (FORMAT PARQUET)")
    results = modules["quality_checks"].run_all(built_lake)
    failed_names = {r.name for r in results if not r.passed and r.severity == "critical"}
    assert "unique(ride_id)" in failed_names
    assert "no_duplicate_rows" in failed_names


def test_check_errors_report_instead_of_crashing(modules, built_lake, tmp_path):
    rules = tmp_path / "rules.yml"
    rules.write_text(
        "datasets:\n"
        "  - name: silver_trips\n"
        "    format: parquet\n"
        "    path: data/silver/trips/*/*.parquet\n"
        "    checks:\n"
        "      - {type: not_null, columns: [no_such_column], severity: critical}\n",
        encoding="utf-8",
    )
    results = modules["quality_checks"].run_all(built_lake, rules_file=rules)
    assert len(results) == 1
    assert not results[0].passed and "errored" in results[0].name
