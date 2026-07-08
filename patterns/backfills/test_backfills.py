import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "pattern_backfill", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

START, END = date(2026, 5, 1), date(2026, 5, 10)


def test_chunk_plan_covers_range_oldest_first_no_gaps():
    chunks = m.plan_chunks(START, END, chunk_days=4)
    assert chunks == [
        (date(2026, 5, 1), date(2026, 5, 4)),
        (date(2026, 5, 5), date(2026, 5, 8)),
        (date(2026, 5, 9), date(2026, 5, 10)),  # ragged tail handled
    ]


def test_invalid_ranges_fail_loudly():
    with pytest.raises(ValueError, match="after end"):
        m.plan_chunks(END, START, 7)
    with pytest.raises(ValueError, match="chunk_days"):
        m.plan_chunks(START, END, 0)


def test_dry_run_touches_nothing_and_shows_the_full_plan(tmp_path):
    executed = []
    driver = m.BackfillDriver(tmp_path / "ledger.ndjson", executed.append)
    report = driver.execute(START, END, chunk_days=4, dry_run=True)
    assert executed == []
    assert not (tmp_path / "ledger.ndjson").exists()
    assert len(report["planned"]) == 10


def test_full_run_processes_every_day_in_order(tmp_path):
    executed = []
    driver = m.BackfillDriver(tmp_path / "ledger.ndjson", executed.append)
    report = driver.execute(START, END, chunk_days=4)
    assert report["ran"] == 10 and report["skipped"] == 0
    assert executed == sorted(executed)  # causal order


def test_failure_stops_and_resume_skips_completed_days(tmp_path):
    executed = []

    def flaky(day: date) -> None:
        if day == date(2026, 5, 6) and not any(d == day for d in executed):
            executed.append(day)  # it DID attempt
            raise RuntimeError("warehouse hiccup")
        executed.append(day)

    driver = m.BackfillDriver(tmp_path / "ledger.ndjson", flaky)
    with pytest.raises(RuntimeError):
        driver.execute(START, END, chunk_days=4)

    resumed = m.BackfillDriver(tmp_path / "ledger.ndjson", executed.append)
    report = resumed.execute(START, END, chunk_days=4)
    assert report["skipped"] == 5  # days 1-5 not redone
    assert report["ran"] == 5  # days 6-10 completed


def test_completed_backfill_rerun_is_all_skips(tmp_path):
    driver = m.BackfillDriver(tmp_path / "ledger.ndjson", lambda d: None)
    driver.execute(START, END, chunk_days=7)
    report = driver.execute(START, END, chunk_days=7)
    assert report == {"chunks": 2, "ran": 0, "skipped": 10, "planned": [], "dry_run": False}
