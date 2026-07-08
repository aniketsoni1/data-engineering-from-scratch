"""The incident, replayed as assertions — detection, radius, fix, parity."""

import importlib.util
import sys
from pathlib import Path

import duckdb
import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_18_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_diff_detects_removed_added_and_flags_breaking():
    diff = main.diff_schemas(main.WEEK24, main.WEEK25)
    assert diff.removed == ["order_total", "currency"]
    assert diff.added == ["total_amount", "currency_code", "payment_method"]
    assert diff.is_breaking


def test_rename_heuristic_pairs_positionally_and_stays_humble():
    diff = main.diff_schemas(main.WEEK24, main.WEEK25)
    assert diff.likely_renames == {
        "order_total": "total_amount",
        "currency": "currency_code",
    }
    # payment_method is genuinely NEW — not misdiagnosed as a rename target:
    assert "payment_method" not in diff.likely_renames.values()


def test_blast_radius_finds_money_consumers_but_not_count_consumer():
    diff = main.diff_schemas(main.WEEK24, main.WEEK25)
    impacted = main.blast_radius(diff)
    assert set(impacted) == {"weekly_revenue.sql", "customer_ltv.sql"}
    assert impacted["weekly_revenue.sql"] == ["order_total", "currency"]
    # order_counts.sql touches no drifted column — correctly out of the radius.


def test_consumers_break_without_the_adapter():
    with duckdb.connect(":memory:") as con:
        main.load_feed(con, main.WEEK25, "raw_week25")
        con.execute("CREATE VIEW orders_feed AS SELECT * FROM raw_week25")
        with pytest.raises(duckdb.BinderException):
            main.run_consumers(con)  # order_total no longer exists


def test_adapter_restores_the_old_contract_and_consumers_run():
    with duckdb.connect(":memory:") as con:
        main.load_feed(con, main.WEEK25, "raw_week25")
        main.build_adapter(con, "raw_week25")
        results = main.run_consumers(con)
        assert set(results) == {"weekly_revenue.sql", "customer_ltv.sql", "order_counts.sql"}
        assert all(rows for rows in results.values())


def test_adapter_normalizes_the_sneaky_lowercase_currency():
    with duckdb.connect(":memory:") as con:
        main.load_feed(con, main.WEEK25, "raw_week25")
        main.build_adapter(con, "raw_week25")
        revenue = dict(
            con.execute(
                "SELECT order_date::VARCHAR, ROUND(SUM(order_total), 2) FROM orders_feed "
                "WHERE currency = 'USD' GROUP BY 1 ORDER BY 1"
            ).fetchall()
        )
        # 06-15 includes the paypal row whose currency arrived as 'usd':
        assert revenue["2026-06-15"] == 99.50 + 180.00
        assert revenue["2026-06-17"] == 22.99 + 130.00


def test_recovery_parity_holds_to_the_cent():
    with duckdb.connect(":memory:") as con:
        main.load_feed(con, main.WEEK25, "raw_week25")
        main.build_adapter(con, "raw_week25")
        check = main.verify_recovery(con)
    assert check["parity"] is True
    assert check["adapted_revenue"] == 917.74  # hand-summed from week 25
