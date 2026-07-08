"""DQ engine tests: every check type, severity gating, sabotage drills."""

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_10_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def by_check(results, needle):
    return next(r for r in results if needle in r.check)


def test_full_run_matches_expected_outcome():
    results = main.run_rules()
    assert len(results) == 10
    failed = [r for r in results if not r.passed]
    # exactly one deliberate finding: the 'express' status (warn severity)
    assert len(failed) == 1
    assert failed[0].check == "accepted_values(status)"
    assert failed[0].severity == "warn"
    assert not failed[0].blocking


def test_critical_failures_gate_but_warns_do_not():
    results = main.run_rules()
    assert not any(r.blocking for r in results)  # warn finding doesn't block


def test_referential_integrity_catches_orphans(tmp_path):
    for f in ("orders.csv", "customers.csv", "rules.yml"):
        (tmp_path / f).write_text(
            (DATA / "sample" / f).read_text(encoding="utf-8"), encoding="utf-8"
        )
    with (tmp_path / "orders.csv").open("a", encoding="utf-8") as fh:
        fh.write("o2009,c99,completed,10.00,2026-06-04\n")  # orphan customer
    results = main.run_rules(tmp_path / "rules.yml", tmp_path)
    ri = by_check(results, "referential_integrity")
    assert not ri.passed and ri.blocking
    assert "1 orphan" in ri.observed


def test_schema_drift_is_detected(tmp_path):
    for f in ("customers.csv", "rules.yml"):
        (tmp_path / f).write_text(
            (DATA / "sample" / f).read_text(encoding="utf-8"), encoding="utf-8"
        )
    # Producer renamed a column: ordered_at -> order_ts. Classic silent breakage.
    orders = (DATA / "sample" / "orders.csv").read_text(encoding="utf-8")
    (tmp_path / "orders.csv").write_text(orders.replace("ordered_at", "order_ts"), encoding="utf-8")
    results = main.run_rules(tmp_path / "rules.yml", tmp_path)
    drift = by_check(results, "schema")
    assert not drift.passed and drift.severity == "critical"
    assert "drift" in drift.observed


def test_freshness_uses_injected_as_of_date():
    fresh = main.run_rules(as_of=date(2026, 6, 5))
    stale = main.run_rules(as_of=date(2026, 8, 1))
    assert by_check(fresh, "freshness").passed
    assert not by_check(stale, "freshness").passed


def test_duplicate_key_detection(tmp_path):
    for f in ("customers.csv", "rules.yml"):
        (tmp_path / f).write_text(
            (DATA / "sample" / f).read_text(encoding="utf-8"), encoding="utf-8"
        )
    orders = (DATA / "sample" / "orders.csv").read_text(encoding="utf-8")
    (tmp_path / "orders.csv").write_text(
        orders + "o2001,c01,completed,120.00,2026-06-01\n", encoding="utf-8"
    )
    results = main.run_rules(tmp_path / "rules.yml", tmp_path)
    assert not by_check(results, "unique(order_id)").passed
    assert not by_check(results, "no_duplicate_rows").passed


def test_reports_written_and_json_summary_consistent(tmp_path):
    results = main.run_rules()
    md, js = main.write_reports(results, tmp_path)
    assert "Data Quality Report" in md.read_text(encoding="utf-8")
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["summary"]["total"] == len(results)
    assert payload["summary"]["passed"] == sum(r.passed for r in results)
    assert payload["summary"]["critical_failures"] == 0
    assert len(payload["results"]) == len(results)


def test_markdown_matches_committed_contract():
    results = main.run_rules()
    rendered = main.render_markdown(results, main.DEFAULT_AS_OF)
    expected = (DATA / "expected" / "quality_report.md").read_text(encoding="utf-8")
    assert rendered == expected
