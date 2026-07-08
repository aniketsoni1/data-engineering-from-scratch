"""Late-arriving data: reprocess the affected partitions, not the world.

Facts land days after they happened (mobile buffering, partner batch
delays, disputes). Appending them corrupts already-published daily
aggregates; ignoring them under-reports. The batch-world answer:

  1. route incoming facts: on-time vs late (event_date < current window)
  2. record which PARTITIONS the late facts touch
  3. recompute exactly those partitions from the full fact set
     (idempotent partition overwrite — phase 05 — makes this safe)
  4. republish with a `restated_at` marker so consumers can see restatements
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date


def route_facts(facts: list[dict], processing_date: date) -> tuple[list[dict], list[dict]]:
    """Split a batch into on-time (event_date == processing) vs late."""
    on_time = [f for f in facts if f["event_date"] == processing_date]
    late = [f for f in facts if f["event_date"] < processing_date]
    future = [f for f in facts if f["event_date"] > processing_date]
    if future:
        # Clocks ahead of the pipeline are a producer bug, not "early data".
        raise ValueError(f"{len(future)} facts dated in the future — refusing batch")
    return on_time, late


def affected_partitions(late_facts: list[dict]) -> list[date]:
    return sorted({f["event_date"] for f in late_facts})


def recompute_partitions(
    all_facts: list[dict], partitions: list[date], restated_at: date
) -> dict[date, dict]:
    """Rebuild ONLY the touched partitions from the complete fact set."""
    by_day: dict[date, list[dict]] = defaultdict(list)
    for f in all_facts:
        if f["event_date"] in partitions:
            by_day[f["event_date"]].append(f)
    return {
        day: {
            "orders": len(rows),
            "revenue": round(sum(r["amount"] for r in rows), 2),
            "restated_at": restated_at.isoformat(),
        }
        for day, rows in sorted(by_day.items())
    }


def apply_late_batch(
    store: dict[date, dict],
    all_facts: list[dict],
    incoming: list[dict],
    processing_date: date,
) -> dict[str, object]:
    """The full loop: route → mark → recompute → overwrite. Returns a report."""
    on_time, late = route_facts(incoming, processing_date)
    touched = affected_partitions(late)
    all_facts.extend(incoming)

    if on_time:
        store.update(recompute_partitions(all_facts, [processing_date], processing_date))
    if touched:
        store.update(recompute_partitions(all_facts, touched, processing_date))
    return {
        "on_time": len(on_time),
        "late": len(late),
        "restated_partitions": [d.isoformat() for d in touched],
    }
