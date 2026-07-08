import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("pattern_idem", Path(__file__).parent / "example.py")
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

UPPER = lambda b: b.upper()  # noqa: E731


def test_run_twice_second_is_a_free_skip(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    out = tmp_path / "out" / "part.txt"
    assert m.idempotent_run("d1", b"abc", out, UPPER, ledger) == "written"
    assert m.idempotent_run("d1", b"abc", out, UPPER, ledger) == "skipped"
    assert out.read_bytes() == b"ABC"
    assert [e["action"] for e in ledger.entries()] == ["written", "skipped"]


def test_changed_input_rewrites(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    out = tmp_path / "part.txt"
    m.idempotent_run("d1", b"abc", out, UPPER, ledger)
    assert m.idempotent_run("d1", b"abcd", out, UPPER, ledger) == "written"
    assert out.read_bytes() == b"ABCD"


def test_deleted_output_is_rebuilt_despite_matching_fingerprint(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    out = tmp_path / "part.txt"
    m.idempotent_run("d1", b"abc", out, UPPER, ledger)
    out.unlink()  # operator deleted the file
    assert m.idempotent_run("d1", b"abc", out, UPPER, ledger) == "written"


def test_crash_mid_transform_leaves_no_partial_output(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    out = tmp_path / "part.txt"

    def exploding(_: bytes) -> bytes:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        m.idempotent_run("d1", b"abc", out, exploding, ledger)
    assert not out.exists()
    assert list(tmp_path.glob("*.tmp.*")) == []


def test_partitions_are_independent(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    m.idempotent_run("d1", b"abc", tmp_path / "d1.txt", UPPER, ledger)
    assert m.idempotent_run("d2", b"abc", tmp_path / "d2.txt", UPPER, ledger) == "written"


def test_force_rewrites_even_when_skip_conditions_hold(tmp_path):
    ledger = m.RunLedger(tmp_path / "ledger.ndjson")
    out = tmp_path / "part.txt"
    m.idempotent_run("d1", b"abc", out, UPPER, ledger)
    assert m.idempotent_run("d1", b"abc", out, UPPER, ledger, force=True) == "written"
