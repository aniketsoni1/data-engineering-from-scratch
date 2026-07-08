"""Idempotency proven by hostile reruns, mid-write crashes, and mutated input."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_05_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"
RUN_DATE = date(2026, 2, 3)
FIXED_NOW = lambda: "2026-02-04T05:00:00Z"  # noqa: E731


def test_first_run_writes_partition_matching_contract(tmp_path):
    result = main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    assert result.action == "written"
    expected = (DATA / "expected" / "partition_2026-02-03.csv").read_text(encoding="utf-8")
    assert result.partition.read_text(encoding="utf-8") == expected


def test_rerun_with_same_input_is_a_skip(tmp_path):
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    second = main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    assert second.action == "skipped"
    ledger = main.load_ledger(tmp_path / "_ledger.ndjson")
    assert [e["action"] for e in ledger] == ["written", "skipped"]


def test_double_run_produces_identical_lake_bytes(tmp_path):
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    first_bytes = (tmp_path / "date=2026-02-03" / "transactions.csv").read_bytes()
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, force=True, now=FIXED_NOW)
    assert (tmp_path / "date=2026-02-03" / "transactions.csv").read_bytes() == first_bytes


def test_changed_input_overwrites_partition_not_appends(tmp_path):
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    # Producer restates the day: one extra transaction arrives.
    restated = tmp_path / "restated.csv"
    restated.write_text(
        main.SAMPLE_CSV.read_text(encoding="utf-8") + "9099,acct-42,12.34,2026-02-03\n",
        encoding="utf-8",
    )
    result = main.run_batch(restated, tmp_path, RUN_DATE, now=FIXED_NOW)
    assert result.action == "written"
    lines = result.partition.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1 + 5  # header + 4 original + 1 restated — NOT 4+5 appended
    assert lines[-1].startswith("9099,")


def test_crash_mid_write_leaves_no_partial_partition(tmp_path):
    target = tmp_path / "date=2026-02-03" / "transactions.csv"

    def exploding_render() -> str:
        raise RuntimeError("disk full at the worst moment")

    with pytest.raises(RuntimeError):
        main.atomic_write_text(target, exploding_render)
    assert not target.exists()
    assert list(target.parent.glob("*.tmp.*")) == []  # temp cleaned up too


def test_fingerprint_is_stable_and_input_sensitive(tmp_path):
    a = main.fingerprint_file(main.SAMPLE_CSV)
    assert a == main.fingerprint_file(main.SAMPLE_CSV)
    mutated = tmp_path / "m.csv"
    mutated.write_text(main.SAMPLE_CSV.read_text(encoding="utf-8") + "x", encoding="utf-8")
    assert main.fingerprint_file(mutated) != a


def test_ledger_is_append_only_audit_trail(tmp_path):
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, now=FIXED_NOW)
    main.run_batch(main.SAMPLE_CSV, tmp_path, RUN_DATE, force=True, now=FIXED_NOW)
    ledger = main.load_ledger(tmp_path / "_ledger.ndjson")
    assert [e["action"] for e in ledger] == ["written", "skipped", "written"]
    assert all(set(e) == {"run_date", "action", "rows", "fingerprint", "at"} for e in ledger)
