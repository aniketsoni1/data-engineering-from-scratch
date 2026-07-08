"""Streaming semantics pinned: windows, watermarks, late routing, determinism."""

import importlib.util
import sys
from datetime import datetime, timedelta
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_12_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def ts(s: str) -> datetime:
    return datetime.fromisoformat(f"2026-06-10T{s}")


def test_window_assignment_is_pure_arithmetic():
    assert main.window_key(ts("10:00:05")) == "10:00:00"
    assert main.window_key(ts("10:00:59")) == "10:00:00"
    assert main.window_key(ts("10:01:00")) == "10:01:00"


def test_watermark_trails_max_event_time_by_allowed_lateness():
    state = main.StreamState(max_event_time=ts("10:02:15"))
    assert state.watermark(timedelta(seconds=30)) == ts("10:01:45")
    assert main.StreamState().watermark(timedelta(seconds=30)) is None


def test_in_order_batch_aggregates_into_open_windows():
    batches = main.load_batches()
    state = main.process_batch(main.StreamState(), batches[0])
    assert state.open_windows["10:00:00"] == {"events": 3, "clicks": 4}
    assert state.open_windows["10:01:00"] == {"events": 1, "clicks": 3}
    assert state.late_events == []


def test_watermark_closes_windows_whose_end_has_passed():
    batches = main.load_batches()
    state = main.StreamState()
    state = main.process_batch(state, batches[0])  # max ts 10:01:10, wm 10:00:40
    assert state.closed_windows == {}  # 10:00 window end > wm
    state = main.process_batch(state, batches[1])  # max ts 10:02:15, wm 10:01:45
    assert "10:00:00" in state.closed_windows  # end 10:01:00 <= wm → closed
    # Window 10:01 ends at 10:02:00, which is ABOVE the 10:01:45 watermark —
    # it must remain open, still accepting stragglers:
    assert "10:01:00" in state.open_windows
    assert "10:01:00" not in state.closed_windows


def test_slightly_late_event_still_lands_in_its_open_window():
    batches = main.load_batches()
    state = main.StreamState()
    state = main.process_batch(state, batches[0])
    state = main.process_batch(state, batches[1])  # e06 (10:00:40) arrives late...
    total_00 = state.closed_windows.get("10:00:00") or state.open_windows.get("10:00:00")
    # ...but its window was still open when e06 was processed (routing happens
    # before the watermark advance), so it was ACCEPTED:
    assert total_00 == {"events": 4, "clicks": 6}
    assert [e.event_id for e in state.late_events] == []


def test_too_late_event_routes_to_side_output_not_closed_window():
    state = main.run_stream(main.load_batches())
    # e10 (10:00:10) arrived in batch 3, long after window 10:00 closed.
    assert [e.event_id for e in state.late_events] == ["e10"]
    # The closed window was NOT retro-corrupted by the late event:
    assert state.closed_windows["10:00:00"] == {"events": 4, "clicks": 6}


def test_final_results_match_committed_contract():
    state = main.run_stream(main.load_batches())
    expected = (DATA / "expected" / "window_results.csv").read_text(encoding="utf-8")
    assert main.render_results(state) == expected


def test_replaying_the_stream_is_deterministic():
    a = main.run_stream(main.load_batches())
    b = main.run_stream(main.load_batches())
    assert main.render_results(a) == main.render_results(b)
    assert [e.event_id for e in a.late_events] == [e.event_id for e in b.late_events]
