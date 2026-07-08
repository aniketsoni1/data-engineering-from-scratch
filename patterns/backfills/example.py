"""Backfills: reprocessing history without melting anything.

A backfill is a loop over logical dates (phase 05 made the job take the
date as a parameter — this is why). The driver adds what the loop needs
in production:

    plan     — explicit date chunks, oldest first, VISIBLE before running
    dry-run  — print the plan, touch nothing (the step that saves careers)
    resume   — completed chunks recorded in a ledger; rerun skips them
    throttle — bounded chunk size so the source/warehouse survives
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path


def plan_chunks(start: date, end: date, chunk_days: int) -> list[tuple[date, date]]:
    """Inclusive [start, end] split into (chunk_start, chunk_end) pairs, oldest first."""
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    if chunk_days < 1:
        raise ValueError("chunk_days must be >= 1")
    chunks: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + timedelta(days=chunk_days - 1), end)
        chunks.append((cursor, chunk_end))
        cursor = chunk_end + timedelta(days=1)
    return chunks


class BackfillDriver:
    def __init__(self, ledger_path: Path, run_day: Callable[[date], None]):
        self.ledger_path = ledger_path
        self.run_day = run_day

    def _done(self) -> set[str]:
        if not self.ledger_path.is_file():
            return set()
        return {
            json.loads(x)["day"]
            for x in self.ledger_path.read_text(encoding="utf-8").splitlines()
            if json.loads(x)["status"] == "done"
        }

    def _mark(self, day: date, status: str) -> None:
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"day": day.isoformat(), "status": status}) + "\n")

    def execute(
        self, start: date, end: date, chunk_days: int = 7, dry_run: bool = False
    ) -> dict[str, object]:
        """Run (or plan) the backfill. Oldest first so downstream cumulative
        logic (running totals, SCD) sees history in causal order."""
        chunks = plan_chunks(start, end, chunk_days)
        done = self._done()
        planned: list[str] = []
        ran = skipped = 0

        for chunk_start, chunk_end in chunks:
            day = chunk_start
            while day <= chunk_end:
                if day.isoformat() in done:
                    skipped += 1
                elif dry_run:
                    planned.append(day.isoformat())
                else:
                    try:
                        self.run_day(day)  # must be idempotent (phase 05!)
                    except Exception:
                        self._mark(day, "failed")
                        raise  # stop; rerun resumes here
                    self._mark(day, "done")
                    ran += 1
                day += timedelta(days=1)

        return {
            "chunks": len(chunks),
            "ran": ran,
            "skipped": skipped,
            "planned": planned,
            "dry_run": dry_run,
        }
