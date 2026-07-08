import importlib.util
import sys
from pathlib import Path

import duckdb
import pytest

_spec = importlib.util.spec_from_file_location(
    "pattern_dedup", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def _con():
    con = duckdb.connect(":memory:")
    m.setup_demo(con)
    return con


def test_first_wins_keeps_the_original():
    rows = {r[0]: r for r in m.dedup(_con(), "first_wins")}
    assert rows["c1"][4] == "crm.csv"  # earliest source survives


def test_latest_wins_keeps_the_correction():
    rows = {r[0]: r for r in m.dedup(_con(), "latest_wins")}
    assert rows["c1"][4] == "web.csv"


def test_most_complete_keeps_the_fullest_row():
    rows = {r[0]: r for r in m.dedup(_con(), "most_complete")}
    assert rows["c1"][1] == "ada@a.com" and rows["c1"][2] == "555-0101"  # both fields


def test_every_strategy_returns_exactly_one_row_per_key():
    for strategy in m.STRATEGIES:
        rows = m.dedup(_con(), strategy)
        keys = [r[0] for r in rows]
        assert keys == ["c1", "c2"], strategy


def test_unknown_strategy_fails_loudly():
    with pytest.raises(ValueError, match="unknown dedup strategy"):
        m.dedup(_con(), "vibes")


def test_duplicate_report_surfaces_collapse_counts():
    assert m.duplicate_report(_con()) == [("c1", 3), ("c2", 2)]
