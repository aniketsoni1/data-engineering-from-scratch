"""The data test pyramid: what to test at which layer, with running examples.

A pipeline (subscriptions → active-MRR-by-plan mart) plus the four test
layers that guard it, cheapest and most numerous at the bottom:

    L1 unit        pure transform functions, milliseconds, dozens of them
    L2 component   one stage end-to-end against tmp dirs and tiny fixtures
    L3 data tests  assertions on OUTPUT DATA (invariants + golden files)
    L4 workflow    the CI wiring that runs L1-L3 on every push (ci.yml)

The reusable part is the INVARIANT HELPERS: row conservation, key
uniqueness, non-negativity, and golden-file comparison — the four
assertions that catch most pipeline regressions before production does.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "subscriptions.csv"

Row = dict[str, Any]


# --- the pipeline under test (deliberately ordinary) -------------------------


def parse_subscriptions(csv_path: Path) -> list[Row]:
    """Typed loading with an explicit NULL policy for cancelled_at."""
    rows: list[Row] = []
    with csv_path.open(newline="", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            rows.append(
                {
                    "sub_id": raw["sub_id"],
                    "customer": raw["customer"],
                    "plan": raw["plan"],
                    "mrr": float(raw["mrr"]),
                    "started_at": date.fromisoformat(raw["started_at"]),
                    "cancelled_at": (
                        date.fromisoformat(raw["cancelled_at"]) if raw["cancelled_at"] else None
                    ),
                }
            )
    return rows


def active_on(rows: list[Row], as_of: date) -> list[Row]:
    """Pure business rule: active = started on/before as_of, not yet cancelled."""
    return [
        r
        for r in rows
        if r["started_at"] <= as_of and (r["cancelled_at"] is None or r["cancelled_at"] > as_of)
    ]


def mrr_by_plan(rows: list[Row]) -> list[Row]:
    """Aggregate active subscriptions into the mart (sorted for determinism)."""
    agg: dict[str, dict[str, float]] = {}
    for r in rows:
        a = agg.setdefault(r["plan"], {"subscriptions": 0, "mrr": 0.0})
        a["subscriptions"] += 1
        a["mrr"] = round(a["mrr"] + r["mrr"], 2)
    return [
        {"plan": plan, "subscriptions": int(a["subscriptions"]), "mrr": a["mrr"]}
        for plan, a in sorted(agg.items())
    ]


def run_pipeline(csv_path: Path, as_of: date, out_path: Path) -> list[Row]:
    """Component under test at L2: file in → mart file out."""
    mart = mrr_by_plan(active_on(parse_subscriptions(csv_path), as_of))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["plan", "subscriptions", "mrr"])
        writer.writeheader()
        writer.writerows(mart)
    return mart


# --- L3: the reusable invariant helpers (steal these) ------------------------


def assert_row_conservation(inputs: int, kept: int, filtered: int) -> None:
    """Every input row is either kept or accountably filtered — none vanish."""
    if kept + filtered != inputs:
        raise AssertionError(
            f"row leak: {inputs} in, {kept} kept + {filtered} filtered = {kept + filtered}"
        )


def assert_unique_key(rows: list[Row], key: str) -> None:
    seen: set[Any] = set()
    for r in rows:
        if r[key] in seen:
            raise AssertionError(f"duplicate key {key}={r[key]!r}")
        seen.add(r[key])


def assert_non_negative(rows: list[Row], column: str) -> None:
    bad = [r for r in rows if r[column] < 0]
    if bad:
        raise AssertionError(f"{len(bad)} negative values in {column!r}: {bad[:3]}")


def assert_matches_golden(actual_path: Path, golden_path: Path) -> None:
    """Byte-compare output to the reviewed golden file. Update goldens ONLY
    via a deliberate, reviewed regeneration — never to 'make CI green'."""
    actual = actual_path.read_text(encoding="utf-8")
    golden = golden_path.read_text(encoding="utf-8")
    if actual != golden:
        raise AssertionError(
            f"output drifted from golden {golden_path.name} — if intentional, "
            f"regenerate the golden in a reviewed commit"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 6, 1))
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).parent / "_workdir" / "mrr_by_plan.csv"
    )
    args = parser.parse_args()
    mart = run_pipeline(SAMPLE_CSV, args.as_of, args.out)
    for row in mart:
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
