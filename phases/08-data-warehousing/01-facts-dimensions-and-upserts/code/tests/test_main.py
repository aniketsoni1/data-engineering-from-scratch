"""Warehouse-load tests: upsert semantics, key stability, rerun safety."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_08_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample"


def wh(tmp_path):
    return tmp_path / "wh.duckdb"


def test_day1_initial_load_counts(tmp_path):
    stats = main.run_batch(wh(tmp_path), SAMPLE / "day1_orders.csv", "2026-05-01")
    assert stats == {
        "staged": 4,
        "updated": 0,
        "inserted": 3,
        "fact_rows": 4,
        "unknown_products": 0,
    }


def test_scd1_update_changes_attribute_but_never_the_key(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    with main.connect(db) as con:
        key_before, tier_before = con.execute(
            "SELECT customer_key, customer_tier FROM dim_customer WHERE customer_email='ada@example.com'"
        ).fetchone()
    assert tier_before == "gold"

    # Day 2: Ada upgraded to platinum. Same human, same key, new attribute.
    stats = main.run_batch(db, SAMPLE / "day2_orders.csv", "2026-05-02")
    assert stats["updated"] == 1 and stats["inserted"] == 1  # hedy is new
    with main.connect(db) as con:
        key_after, tier_after = con.execute(
            "SELECT customer_key, customer_tier FROM dim_customer WHERE customer_email='ada@example.com'"
        ).fetchone()
    assert tier_after == "platinum"
    assert key_after == key_before


def test_unresolvable_sku_lands_on_unknown_member_not_dropped(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    stats = main.run_batch(db, SAMPLE / "day2_orders.csv", "2026-05-02")
    assert stats["fact_rows"] == 3  # all 3 day-2 orders present
    assert stats["unknown_products"] == 1  # SKU-404 attached to key -1
    with main.connect(db) as con:
        amount = con.execute("SELECT amount FROM fact_orders WHERE product_key = -1").fetchone()[0]
    assert float(amount) == 55.00  # revenue preserved, not lost


def test_rerunning_a_batch_does_not_duplicate_facts(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")  # oops, ran twice
    with main.connect(db) as con:
        n, total = con.execute(
            "SELECT COUNT(*), SUM(amount) FROM fact_orders WHERE order_date = DATE '2026-05-01'"
        ).fetchone()
    assert n == 4
    assert float(total) == 89.00 + 259.00 + 17.00 + 89.00


def test_rerun_does_not_mint_duplicate_dimension_rows(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    with main.connect(db) as con:
        n_customers = con.execute("SELECT COUNT(*) FROM dim_customer").fetchone()[0]
        n_emails = con.execute(
            "SELECT COUNT(DISTINCT customer_email) FROM dim_customer"
        ).fetchone()[0]
    assert n_customers == n_emails == 3


def test_revenue_parity_across_both_days(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    main.run_batch(db, SAMPLE / "day2_orders.csv", "2026-05-02")
    with main.connect(db) as con:
        total = con.execute("SELECT SUM(amount) FROM fact_orders").fetchone()[0]
    # Hand-computed from the CSVs: day1 = 454.00, day2 = 210.00
    assert float(total) == 664.00


def test_unknown_member_exists_exactly_once(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    main.run_batch(db, SAMPLE / "day2_orders.csv", "2026-05-02")
    with main.connect(db) as con:
        rows = con.execute("SELECT COUNT(*) FROM dim_product WHERE product_key = -1").fetchone()[0]
    assert rows == 1


def test_real_product_keys_are_positive_unknown_is_minus_one(tmp_path):
    db = wh(tmp_path)
    main.run_batch(db, SAMPLE / "day1_orders.csv", "2026-05-01")
    with main.connect(db) as con:
        keys = sorted(r[0] for r in con.execute("SELECT product_key FROM dim_product").fetchall())
    assert keys == [-1, 1, 2, 3]
