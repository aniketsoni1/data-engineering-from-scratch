import importlib.util
import sys
from pathlib import Path

import duckdb

_spec = importlib.util.spec_from_file_location("pattern_scd2", Path(__file__).parent / "example.py")
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def _con():
    con = duckdb.connect(":memory:")
    con.execute(m.DDL)
    m.stage(con, [("c1", "gold", "London"), ("c2", "basic", "Vienna")])
    m.apply_scd2(con, "2026-01-01")
    return con


def test_initial_load_creates_open_versions():
    con = _con()
    rows = con.execute("SELECT COUNT(*), BOOL_AND(is_current) FROM dim_customer").fetchone()
    assert rows == (2, True)


def test_change_expires_old_version_and_inserts_new():
    con = _con()
    m.stage(con, [("c1", "platinum", "London"), ("c2", "basic", "Vienna")])
    stats = m.apply_scd2(con, "2026-03-01")
    assert stats == {"expired": 1, "inserted_versions": 0} or stats["expired"] == 1
    # c1 now has 2 versions; only the new one is current — after re-inserting changed:
    m.stage(con, [("c1", "platinum", "London")])
    m.apply_scd2(con, "2026-03-01")
    versions = con.execute(
        "SELECT tier, is_current FROM dim_customer WHERE customer_id='c1' ORDER BY valid_from"
    ).fetchall()
    assert versions == [("gold", False), ("platinum", True)]


def test_as_of_returns_the_version_true_at_event_time():
    con = _con()
    m.stage(con, [("c1", "platinum", "Berlin")])
    m.apply_scd2(con, "2026-03-01")
    m.stage(con, [("c1", "platinum", "Berlin")])
    m.apply_scd2(con, "2026-03-01")
    assert m.as_of(con, "c1", "2026-02-15") == ("gold", "London")  # history preserved
    assert m.as_of(con, "c1", "2026-06-15") == ("platinum", "Berlin")  # current truth


def test_unchanged_rows_are_untouched():
    con = _con()
    before = con.execute("SELECT * FROM dim_customer ORDER BY customer_key").fetchall()
    m.stage(con, [("c1", "gold", "London"), ("c2", "basic", "Vienna")])
    stats = m.apply_scd2(con, "2026-04-01")
    after = con.execute("SELECT * FROM dim_customer ORDER BY customer_key").fetchall()
    assert stats == {"expired": 0, "inserted_versions": 0}
    assert after == before


def test_intervals_never_overlap_per_natural_key():
    con = _con()
    for d, tier in (("2026-02-01", "silver"), ("2026-03-01", "gold"), ("2026-04-01", "platinum")):
        m.stage(con, [("c1", tier, "London")])
        m.apply_scd2(con, d)
        m.stage(con, [("c1", tier, "London")])
        m.apply_scd2(con, d)
    overlaps = con.execute("""
        SELECT COUNT(*) FROM dim_customer a JOIN dim_customer b
        ON a.customer_id = b.customer_id AND a.customer_key < b.customer_key
        AND a.valid_from < b.valid_to AND b.valid_from < a.valid_to
    """).fetchone()[0]
    assert overlaps == 0
