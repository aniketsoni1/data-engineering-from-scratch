"""Case study: the silent schema drift. Detect → blast radius → adapt → verify.

Week 24: the partner feed has `order_total` and `currency`. Week 25: a
"minor upgrade" on their side renames both, adds a column, and starts
mixing the currency's CASE. Nothing crashed — the loader takes whatever
columns arrive. Finance's revenue query quietly returned NULL-sums.

This lesson is the incident, replayed as four functions you keep forever:

1. diff_schemas       — what exactly changed (added/removed/renamed*)
2. blast_radius       — which consumer queries reference removed columns
3. build_adapter      — a rename/normalize view: new feed, old contract
4. verify_recovery    — consumers run again and revenue parity holds

(*) rename detection is a HEURISTIC (same position, similar values) and
is labeled as such — honest tooling says "removed + added, likely renamed".
"""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

LESSON_DIR = Path(__file__).resolve().parents[1]
WEEK24 = LESSON_DIR / "data" / "sample" / "feed_week24.csv"
WEEK25 = LESSON_DIR / "data" / "sample" / "feed_week25.csv"
CONSUMERS_DIR = LESSON_DIR / "data" / "sample" / "consumers"

#: The adapter mapping — the OUTPUT of the incident, applied as a view.
RENAME_MAP = {"total_amount": "order_total", "currency_code": "currency"}


@dataclass
class SchemaDiff:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    likely_renames: dict[str, str] = field(default_factory=dict)  # old -> new

    @property
    def is_breaking(self) -> bool:
        return bool(self.removed)


def read_header(csv_path: Path) -> list[str]:
    with csv_path.open(newline="", encoding="utf-8") as fh:
        return next(csv.reader(fh))


def diff_schemas(old_csv: Path, new_csv: Path) -> SchemaDiff:
    """Column-level diff with positional rename heuristics."""
    old, new = read_header(old_csv), read_header(new_csv)
    diff = SchemaDiff(
        added=[c for c in new if c not in old],
        removed=[c for c in old if c not in new],
    )
    # Heuristic: a removed column whose POSITION now holds an added column
    # is a likely rename. Honest tooling flags it for a human to confirm.
    for old_col in diff.removed:
        pos = old.index(old_col)
        if pos < len(new) and new[pos] in diff.added:
            diff.likely_renames[old_col] = new[pos]
    return diff


def blast_radius(diff: SchemaDiff, consumers_dir: Path = CONSUMERS_DIR) -> dict[str, list[str]]:
    """Which consumer queries reference columns that no longer exist?"""
    impacted: dict[str, list[str]] = {}
    for sql_file in sorted(consumers_dir.glob("*.sql")):
        text = sql_file.read_text(encoding="utf-8")
        hits = [col for col in diff.removed if re.search(rf"\b{re.escape(col)}\b", text)]
        if hits:
            impacted[sql_file.name] = hits
    return impacted


def load_feed(con: duckdb.DuckDBPyConnection, csv_path: Path, table: str) -> None:
    con.execute(
        f"CREATE OR REPLACE TABLE {table} AS "
        f"SELECT * FROM read_csv_auto('{csv_path.as_posix()}', header = true)"
    )


def build_adapter(
    con: duckdb.DuckDBPyConnection, raw_table: str, rename_map: dict[str, str] = RENAME_MAP
) -> None:
    """The fix: a view that restores the OLD contract over the NEW feed.

    Renames map back, currency case is normalized (the sneaky second bug),
    and new columns pass through. Consumers keep querying `orders_feed`
    exactly as before — the adapter absorbs the drift at ONE choke point.
    """
    cols = [d[0] for d in con.execute(f"SELECT * FROM {raw_table} LIMIT 0").description]
    select_parts = []
    for col in cols:
        target = rename_map.get(col, col)
        if target == "currency":
            select_parts.append(f"UPPER({col}) AS {target}")  # normalize case too
        else:
            select_parts.append(f"{col} AS {target}" if target != col else col)
    con.execute(
        f"CREATE OR REPLACE VIEW orders_feed AS SELECT {', '.join(select_parts)} FROM {raw_table}"
    )


def run_consumers(
    con: duckdb.DuckDBPyConnection, consumers_dir: Path = CONSUMERS_DIR
) -> dict[str, list[tuple]]:
    """Execute every consumer query against orders_feed; return their rows."""
    results: dict[str, list[tuple]] = {}
    for sql_file in sorted(consumers_dir.glob("*.sql")):
        results[sql_file.name] = con.execute(sql_file.read_text(encoding="utf-8")).fetchall()
    return results


def verify_recovery(con: duckdb.DuckDBPyConnection) -> dict[str, float]:
    """Post-fix parity: adapted week-25 revenue must equal the raw truth."""
    adapted = con.execute(
        "SELECT ROUND(SUM(order_total), 2) FROM orders_feed WHERE currency = 'USD'"
    ).fetchone()[0]
    raw_truth = con.execute(
        "SELECT ROUND(SUM(total_amount), 2) FROM raw_week25 WHERE UPPER(currency_code) = 'USD'"
    ).fetchone()[0]
    return {
        "adapted_revenue": float(adapted),
        "raw_truth": float(raw_truth),
        "parity": float(adapted) == float(raw_truth),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    diff = diff_schemas(WEEK24, WEEK25)
    print(f"removed: {diff.removed}\nadded: {diff.added}")
    print(f"likely renames (confirm with producer!): {diff.likely_renames}")
    print(f"breaking: {diff.is_breaking}")

    impacted = blast_radius(diff)
    print(f"blast radius: {impacted}")

    with duckdb.connect(":memory:") as con:
        load_feed(con, WEEK25, "raw_week25")
        build_adapter(con, "raw_week25")
        results = run_consumers(con)
        for name, rows in results.items():
            print(f"{name}: {len(rows)} rows OK")
        print(verify_recovery(con))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
