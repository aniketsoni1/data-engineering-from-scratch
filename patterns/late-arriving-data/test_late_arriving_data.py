import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("pattern_late", Path(__file__).parent / "example.py")
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

D1, D2, D3 = date(2026, 6, 1), date(2026, 6, 2), date(2026, 6, 3)


def _seed():
    facts = [
        {"event_date": D1, "amount": 100.0},
        {"event_date": D1, "amount": 50.0},
        {"event_date": D2, "amount": 80.0},
    ]
    store = m.recompute_partitions(facts, [D1, D2], D2)
    return store, facts


def test_router_splits_on_time_vs_late():
    on_time, late = m.route_facts(
        [{"event_date": D3, "amount": 1}, {"event_date": D1, "amount": 2}], D3
    )
    assert len(on_time) == 1 and len(late) == 1


def test_future_dated_facts_refuse_the_batch():
    with pytest.raises(ValueError, match="future"):
        m.route_facts([{"event_date": D3, "amount": 1}], D1)


def test_late_fact_restates_only_its_own_partition():
    store, facts = _seed()
    d2_before = dict(store[D2])
    report = m.apply_late_batch(store, facts, [{"event_date": D1, "amount": 25.0}], D3)
    assert report["restated_partitions"] == ["2026-06-01"]
    assert store[D1]["revenue"] == 175.0 and store[D1]["orders"] == 3
    assert store[D2]["revenue"] == d2_before["revenue"]  # untouched partition


def test_restatement_marker_shows_when_numbers_moved():
    store, facts = _seed()
    m.apply_late_batch(store, facts, [{"event_date": D1, "amount": 25.0}], D3)
    assert store[D1]["restated_at"] == "2026-06-03"  # consumers can SEE it


def test_mixed_batch_updates_today_and_restates_history():
    store, facts = _seed()
    report = m.apply_late_batch(
        store,
        facts,
        [
            {"event_date": D3, "amount": 10.0},
            {"event_date": D3, "amount": 20.0},
            {"event_date": D2, "amount": 5.0},
        ],
        D3,
    )
    assert report == {"on_time": 2, "late": 1, "restated_partitions": ["2026-06-02"]}
    assert store[D3]["revenue"] == 30.0
    assert store[D2]["revenue"] == 85.0


def test_reapplying_the_same_late_batch_is_not_idempotent_by_itself():
    """Honest edge: this pattern makes RESTATEMENT safe, not RE-DELIVERY.
    Pair it with dedup (patterns/deduplication) for at-least-once sources."""
    store, facts = _seed()
    late = [{"event_date": D1, "amount": 25.0}]
    m.apply_late_batch(store, facts, late, D3)
    m.apply_late_batch(store, facts, late, D3)  # same batch again
    assert store[D1]["revenue"] == 200.0  # counted twice!
