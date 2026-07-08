"""An idempotent daily batch job: rerun it all day, get the same lake.

Three mechanisms, each independently useful, unbeatable together:

1. **Atomic writes** — write to `<file>.tmp.<pid>`, then `os.replace()`.
   Readers can never observe a half-written partition.
2. **Partition overwrite** — output is keyed by logical date
   (`date=YYYY-MM-DD/transactions.csv`); a rerun REPLACES the partition
   instead of appending duplicates.
3. **Run ledger** — every run appends a manifest entry with the input's
   SHA-256 fingerprint. Same fingerprint + existing output ⇒ skip (no-op).

The test suite kills a write mid-flight and reruns everything twice —
the lake must come out identical. That is the definition of idempotent.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "transactions.csv"

OUTPUT_COLUMNS = ["txn_id", "account", "amount", "txn_date"]


@dataclass(frozen=True)
class RunResult:
    run_date: date
    action: str  # "written" | "skipped"
    rows: int
    fingerprint: str
    partition: Path


def fingerprint_file(path: Path) -> str:
    """SHA-256 of the input bytes — the identity of a batch."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_write_text(path: Path, render: Callable[[], str]) -> None:
    """Write via temp file + os.replace: readers see old or new, never half.

    `render` is called lazily so a failure while producing content leaves
    nothing behind but the temp file, which we remove.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    try:
        tmp.write_text(render(), encoding="utf-8")
        os.replace(tmp, path)  # atomic on POSIX & NTFS within one filesystem
    finally:
        tmp.unlink(missing_ok=True)


def select_day(input_csv: Path, run_date: date) -> list[dict[str, str]]:
    """Filter the feed to the logical date, sorted for byte-stable output."""
    with input_csv.open(newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["txn_date"] == run_date.isoformat()]
    return sorted(rows, key=lambda r: int(r["txn_id"]))


def render_partition(rows: list[dict[str, str]]) -> str:
    """Deterministic CSV rendering (fixed column order, \n endings)."""
    lines = [",".join(OUTPUT_COLUMNS)]
    lines += [",".join(r[c] for c in OUTPUT_COLUMNS) for r in rows]
    return "\n".join(lines) + "\n"


def load_ledger(ledger_path: Path) -> list[dict]:
    if not ledger_path.is_file():
        return []
    return [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines()]


def append_ledger(ledger_path: Path, entry: dict) -> None:
    """The ledger is append-only NDJSON: an audit log, never rewritten."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def run_batch(
    input_csv: Path,
    lake_dir: Path,
    run_date: date,
    force: bool = False,
    now: Callable[[], str] | None = None,
) -> RunResult:
    """The daily job. Reruns are free; changed input rewrites the partition."""
    now = now or (lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    partition = lake_dir / f"date={run_date.isoformat()}" / "transactions.csv"
    ledger_path = lake_dir / "_ledger.ndjson"

    fp = fingerprint_file(input_csv)
    previous = [
        e
        for e in load_ledger(ledger_path)
        if e["run_date"] == run_date.isoformat() and e["action"] == "written"
    ]
    if previous and previous[-1]["fingerprint"] == fp and partition.is_file() and not force:
        # Same input, output present: the work is already done. Skip.
        result = RunResult(run_date, "skipped", previous[-1]["rows"], fp, partition)
        append_ledger(
            ledger_path,
            {
                "run_date": run_date.isoformat(),
                "action": "skipped",
                "rows": result.rows,
                "fingerprint": fp,
                "at": now(),
            },
        )
        return result

    rows = select_day(input_csv, run_date)
    atomic_write_text(partition, lambda: render_partition(rows))  # replace, never append
    append_ledger(
        ledger_path,
        {
            "run_date": run_date.isoformat(),
            "action": "written",
            "rows": len(rows),
            "fingerprint": fp,
            "at": now(),
        },
    )
    return RunResult(run_date, "written", len(rows), fp, partition)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--lake", type=Path, default=Path(__file__).parent / "_workdir" / "lake")
    parser.add_argument("--run-date", type=date.fromisoformat, default=date(2026, 2, 3))
    parser.add_argument("--force", action="store_true", help="rewrite even if fingerprint matches")
    args = parser.parse_args()

    result = run_batch(args.input, args.lake, args.run_date, force=args.force)
    print(f"{result.action}: {result.partition} rows={result.rows} fp={result.fingerprint[:12]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
