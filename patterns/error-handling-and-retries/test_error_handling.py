import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "pattern_errors", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def test_transient_failures_retry_then_succeed():
    calls, waits = [], []

    @m.retry(max_attempts=3, sleep=waits.append, jitter=0)
    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise m.TransientError("hiccup")
        return "ok"

    assert flaky() == "ok"
    assert len(calls) == 3
    assert waits == [0.2, 0.4]  # exponential, deterministic


def test_budget_exhaustion_reraises_the_last_error():
    @m.retry(max_attempts=2, sleep=lambda s: None)
    def hopeless():
        raise m.TransientError("still down")

    with pytest.raises(m.TransientError):
        hopeless()


def test_permanent_errors_fail_fast_without_any_retry():
    calls = []

    @m.retry(max_attempts=5, sleep=lambda s: None)
    def broken():
        calls.append(1)
        raise m.PermanentError("bad contract")

    with pytest.raises(m.PermanentError):
        broken()
    assert len(calls) == 1  # zero wasted retries


def test_jitter_spreads_delays_within_bounds():
    waits = []

    @m.retry(max_attempts=4, base_delay=1.0, jitter=0.5, sleep=waits.append)
    def always():
        raise m.TransientError("x")

    with pytest.raises(m.TransientError):
        always()
    assert len(waits) == 3
    assert all(w != 1.0 for w in waits)  # jitter moved every delay
    assert 0.5 <= waits[0] <= 1.5


def test_dead_letter_queue_preserves_record_error_and_stage(tmp_path):
    dlq = m.DeadLetterQueue(tmp_path / "dlq.ndjson")

    def handler(r):
        if r["amount"] < 0:
            raise m.PermanentError(f"negative amount {r['amount']}")
        return {**r, "ok": True}

    out = m.process_batch(
        [{"id": 1, "amount": 5}, {"id": 2, "amount": -3}, {"id": 3, "amount": 7}], handler, dlq
    )
    assert [r["id"] for r in out] == [1, 3]  # good records flowed on
    (entry,) = dlq.entries()
    assert entry["record"]["id"] == 2
    assert entry["error_type"] == "PermanentError"
    assert entry["stage"] == "transform"


def test_transient_error_in_batch_aborts_instead_of_dead_lettering():
    dlq = m.DeadLetterQueue(Path("/nonexistent/never-written.ndjson"))

    def handler(r):
        raise m.TransientError("warehouse down")

    with pytest.raises(m.TransientError):
        m.process_batch([{"id": 1}], handler, dlq)  # systemic ≠ record problem
