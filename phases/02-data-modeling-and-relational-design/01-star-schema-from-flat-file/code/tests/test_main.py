"""Star schema tests: dedup, key discipline, losslessness, contract files."""

import importlib.util
import sys
from pathlib import Path

import duckdb

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_02_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def _star_con():
    con = duckdb.connect(":memory:")
    main.load_flat(con)
    main.build_star(con)
    return con


def test_dimensions_deduplicate_entities():
    con = _star_con()
    assert con.execute("SELECT COUNT(*) FROM dim_customer").fetchone()[0] == 4
    assert con.execute("SELECT COUNT(*) FROM dim_product").fetchone()[0] == 5
    assert con.execute("SELECT COUNT(*) FROM raw_sales").fetchone()[0] == 12


def test_surrogate_keys_dense_and_unique():
    con = _star_con()
    keys = [
        r[0]
        for r in con.execute(
            "SELECT customer_key FROM dim_customer ORDER BY customer_key"
        ).fetchall()
    ]
    assert keys == list(range(1, len(keys) + 1))


def test_fact_grain_equals_source_grain():
    con = _star_con()
    n_fact = con.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
    n_raw = con.execute("SELECT COUNT(*) FROM raw_sales").fetchone()[0]
    assert n_fact == n_raw == 12


def test_revenue_survives_refactor_to_the_cent():
    con = _star_con()
    diff = con.execute(main.VERIFICATION_QUERIES["revenue_preserved_to_the_cent"]).fetchone()[0]
    assert diff == 0


def test_no_orphan_foreign_keys_anywhere():
    checks = main.run()
    orphan_checks = {k: v for k, v in checks.items() if k.startswith("no_orphan")}
    assert orphan_checks and all(v == 0 for v in orphan_checks.values())


def test_date_dimension_attributes():
    con = _star_con()
    row = con.execute(
        "SELECT year, month, day_name, is_weekend FROM dim_date WHERE date_key = 20260117"
    ).fetchone()
    assert row == (2026, 1, "Saturday", True)


def test_fact_contains_only_keys_and_measures():
    con = _star_con()
    cols = [d[0] for d in con.execute("SELECT * FROM fact_orders LIMIT 0").description]
    assert cols == ["order_id", "customer_key", "product_key", "date_key", "quantity", "amount"]


def test_exports_match_committed_contracts(tmp_path):
    main.run(outdir=tmp_path)
    for table in ("dim_customer", "dim_product", "fact_orders"):
        actual = (tmp_path / f"{table}.csv").read_text(encoding="utf-8")
        expected = (DATA / "expected" / f"{table}.csv").read_text(encoding="utf-8")
        assert actual == expected, f"{table} drifted from the committed contract"
