"""Mini-dbt tests: ref parsing, DAG order, cycles, materialization, tests-of-tests."""

import importlib.util
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_09_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_parse_refs_finds_all_reference_styles():
    sql = "SELECT * FROM {{ ref('a') }} JOIN {{ref(\"b\")}} USING (id)"
    assert main.parse_refs(sql) == ["a", "b"]


def test_dag_excludes_seed_refs_but_orders_model_refs():
    models = main.load_models()
    dag = main.build_dag(models)
    assert dag["stg_customers"] == set()  # raw_customers is a seed
    assert dag["mart_customer_revenue"] == {"stg_customers", "stg_orders"}


def test_topo_sort_runs_dependencies_first():
    order = main.topo_sort(main.build_dag(main.load_models()))
    assert order.index("stg_customers") < order.index("mart_customer_revenue")
    assert order.index("stg_orders") < order.index("mart_customer_revenue")


def test_topo_sort_detects_cycles_with_readable_error():
    with pytest.raises(ValueError, match="cycle detected"):
        main.topo_sort({"a": {"b"}, "b": {"a"}})


def test_run_project_materializes_all_models_and_passes_all_tests():
    con, order, results = main.run_project()
    try:
        tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
        assert {"stg_customers", "stg_orders", "mart_customer_revenue"} <= tables
        assert len(results) == 10
        assert all(r.passed for r in results), [r for r in results if not r.passed]
    finally:
        con.close()


def test_mart_matches_committed_contract(tmp_path):
    con, _, _ = main.run_project()
    try:
        out = tmp_path / "mart.csv"
        con.execute(
            f"COPY (SELECT * FROM mart_customer_revenue ORDER BY customer_id) "
            f"TO '{out.as_posix()}' (HEADER)"
        )
        expected = (DATA / "expected" / "mart_customer_revenue.csv").read_text(encoding="utf-8")
        assert out.read_text(encoding="utf-8") == expected
    finally:
        con.close()


def test_schema_tests_actually_catch_violations(tmp_path):
    # Sabotage a copy of the seeds: duplicate an order id + orphan customer ref.
    bad_seeds = tmp_path / "seeds"
    bad_seeds.mkdir()
    for f in main.SEEDS_DIR.glob("*.csv"):
        (bad_seeds / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    with (bad_seeds / "raw_orders.csv").open("a", encoding="utf-8") as fh:
        fh.write("o1001,c99,completed,10.00,2026-03-07\n")  # dup id + unknown customer

    con, _, results = main.run_project(seeds_dir=bad_seeds)
    try:
        failed = {(r.model, r.test) for r in results if not r.passed}
        assert ("stg_orders", "unique") in failed
        assert ("stg_orders", "relationships") in failed
    finally:
        con.close()
