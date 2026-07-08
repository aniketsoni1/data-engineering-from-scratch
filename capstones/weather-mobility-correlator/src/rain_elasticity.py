"""Starter core: precipitation-bucket elasticity with honest small-sample handling.

The headline question: how much does rain dent ridership? The honest
answer requires bucketing, minimum samples, and refusing to print
percentages computed from two days of data.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import fmean

BUCKETS = (
    ("dry", 0.0, 0.1),
    ("drizzle", 0.1, 2.0),
    ("wet", 2.0, 10.0),
    ("downpour", 10.0, float("inf")),
)


@dataclass(frozen=True)
class BucketStat:
    bucket: str
    days: int
    avg_trips: float | None  # None when below min_days
    vs_dry_pct: float | None


def bucket_for(precip_mm: float) -> str:
    for name, lo, hi in BUCKETS:
        if lo <= precip_mm < hi:
            return name
    raise ValueError(f"negative precipitation? {precip_mm}")


def elasticity(daily: list[dict], min_days: int = 3) -> list[BucketStat]:
    """daily: [{'precip_mm': float, 'trips': int}, ...] → per-bucket stats.

    Buckets under min_days report None — no fake percentages from thin data.
    """
    grouped: dict[str, list[int]] = {name: [] for name, *_ in BUCKETS}
    for day in daily:
        grouped[bucket_for(day["precip_mm"])].append(day["trips"])

    dry = grouped["dry"]
    dry_avg = fmean(dry) if len(dry) >= min_days else None
    out: list[BucketStat] = []
    for name, *_ in BUCKETS:
        values = grouped[name]
        if len(values) < min_days:
            out.append(BucketStat(name, len(values), None, None))
            continue
        avg = round(fmean(values), 1)
        vs_dry = round((avg - dry_avg) / dry_avg * 100, 1) if dry_avg else None
        out.append(BucketStat(name, len(values), avg, vs_dry))
    return out
