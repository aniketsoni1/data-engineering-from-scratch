"""Each window pattern verified against hand-computed truths."""

import importlib.util
import sys
from datetime import date, datetime
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_07_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_dedup_removes_the_duplicated_ride():
    rows = main.dedup()
    ride_ids = [r[0] for r in rows]
    assert len(ride_ids) == 21  # 22 raw rows, r020 appears twice
    assert len(set(ride_ids)) == 21


def test_running_total_is_monotonic_and_ends_at_grand_total():
    rows = main.running_total()
    cumulative = [r[2] for r in rows]
    assert cumulative == sorted(cumulative)
    grand_total = round(sum(r[1] for r in rows), 2)
    assert cumulative[-1] == grand_total


def test_running_total_matches_committed_contract():
    rows = main.running_total()
    expected_lines = (
        (DATA / "expected" / "running_total.csv")
        .read_text(encoding="utf-8")
        .strip()
        .splitlines()[1:]
    )
    assert len(rows) == len(expected_lines)
    for row, line in zip(rows, expected_lines):
        e_date, e_rev, e_cum = line.split(",")
        assert row[0] == date.fromisoformat(e_date)
        assert (row[1], row[2]) == (float(e_rev), float(e_cum))


def test_moving_average_uses_a_bounded_trailing_frame():
    rows = main.moving_average()
    # Day 1: avg of itself. Day 3: avg of days 1-3. Day 4+: only 3 days back.
    assert rows[0][2] == rows[0][1]
    d1, d2, d3 = rows[0][1], rows[1][1], rows[2][1]
    assert rows[2][2] == round((d1 + d2 + d3) / 3, 2)
    d4 = rows[3][1]
    assert rows[3][2] == round((d2 + d3 + d4) / 3, 2)  # day 1 fell out of the frame


def test_top_n_returns_exactly_n_per_rider_ordered():
    rows = main.top_n_per_group(n=2)
    by_rider = {}
    for rider, ride, dur in rows:
        by_rider.setdefault(rider, []).append(dur)
    assert set(by_rider) == {"u1", "u2", "u3"}
    for durations in by_rider.values():
        assert len(durations) == 2
        assert durations == sorted(durations, reverse=True)
    assert by_rider["u3"] == [52, 41]


def test_sessionize_splits_on_gap_and_keeps_close_rides_together():
    rows = main.sessionize(gap_min=60)
    u1 = [(ts, sid) for rider, ts, sid in rows if rider == "u1"]
    # u1's first two rides are 42 min apart → same session; next ride is hours later.
    assert u1[0][1] == 1 and u1[1][1] == 1
    assert u1[2][1] == 2
    # Sessions numbers are dense positive integers per rider.
    session_ids = sorted({sid for _, sid in u1})
    assert session_ids == list(range(1, len(session_ids) + 1))


def test_sessionize_first_ride_starts_session_one():
    rows = main.sessionize()
    firsts = {}
    for rider, ts, sid in rows:
        firsts.setdefault(rider, sid)
    assert all(sid == 1 for sid in firsts.values())
    assert isinstance(rows[0][1], datetime)
