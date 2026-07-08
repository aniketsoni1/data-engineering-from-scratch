import importlib.util
import sys
from pathlib import Path

import duckdb

_spec = importlib.util.spec_from_file_location(
    "pattern_incremental", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def _demo(tmp_path):
    con = duckdb.connect(":memory:")
    m.setup_demo(con)
    return con, tmp_path / "state.json"


def test_first_run_extracts_everything_and_sets_watermark(tmp_path):
    con, state = _demo(tmp_path)
    assert m.incremental_sync(con, state) == {"extracted": 3}
    assert m.read_watermark(state).isoformat() == "2026-06-01T10:10:00"


def test_second_run_with_no_changes_reextracts_only_overlap(tmp_path):
    con, state = _demo(tmp_path)
    m.incremental_sync(con, state)
    result = m.incremental_sync(con, state)  # nothing new in source
    # cutoff = watermark(10:10) - 10min = 10:00; rows at 10:05 & 10:10 re-read,
    # the 10:00 row sits exactly ON the cutoff and is excluded (strict >):
    assert result["extracted"] == 2
    assert con.execute("SELECT COUNT(*) FROM target_rows").fetchone()[0] == 3  # no dups!


def test_late_arriving_commit_inside_overlap_is_caught(tmp_path):
    con, state = _demo(tmp_path)
    m.incremental_sync(con, state)
    # A row COMMITS late with a timestamp older than the watermark:
    con.execute("INSERT INTO source_rows VALUES (4, 'late', '2026-06-01 10:07:00')")
    m.incremental_sync(con, state)
    assert con.execute("SELECT COUNT(*) FROM target_rows").fetchone()[0] == 4


def test_updates_overwrite_rather_than_duplicate(tmp_path):
    con, state = _demo(tmp_path)
    m.incremental_sync(con, state)
    con.execute("UPDATE source_rows SET payload='A2', updated_at='2026-06-01 11:00:00' WHERE id=1")
    m.incremental_sync(con, state)
    rows = con.execute("SELECT payload FROM target_rows WHERE id=1").fetchall()
    assert rows == [("A2",)]


def test_watermark_advances_to_newest_seen(tmp_path):
    con, state = _demo(tmp_path)
    m.incremental_sync(con, state)
    con.execute("INSERT INTO source_rows VALUES (5, 'new', '2026-06-01 12:00:00')")
    m.incremental_sync(con, state)
    assert m.read_watermark(state).isoformat() == "2026-06-01T12:00:00"
