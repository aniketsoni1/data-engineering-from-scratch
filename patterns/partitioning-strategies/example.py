"""Partitioning strategies: prune more, pay less — but mind the file count.

Partitioning is an index you build with directories. The two failure modes
pull in opposite directions:
  * too COARSE  -> queries scan everything (no pruning)
  * too FINE    -> small-files disease (per-file overhead dominates)

This module gives the arithmetic for choosing: estimate partition count
and average partition size for candidate keys, score them against target
file sizes, and estimate pruning payoff for a known query pattern.
"""

from __future__ import annotations

from dataclasses import dataclass

TARGET_MIN_MB = 16  # below this, per-file overhead starts to dominate
TARGET_MAX_MB = 1024  # above this, parallelism and retries suffer


@dataclass(frozen=True)
class PartitionPlan:
    keys: tuple[str, ...]
    partition_count: int
    avg_partition_mb: float
    verdict: str  # "good" | "too-fine" | "too-coarse"


def evaluate_plan(
    total_mb: float, keys: tuple[str, ...], cardinalities: dict[str, int]
) -> PartitionPlan:
    """Estimate partitions = product of key cardinalities; judge avg size."""
    count = 1
    for k in keys:
        if k not in cardinalities:
            raise KeyError(f"unknown partition key {k!r}")
        count *= cardinalities[k]
    avg = total_mb / count if count else total_mb
    if avg < TARGET_MIN_MB:
        verdict = "too-fine"
    elif avg > TARGET_MAX_MB:
        verdict = "too-coarse"
    else:
        verdict = "good"
    return PartitionPlan(keys, count, round(avg, 2), verdict)


def best_plan(
    total_mb: float, candidates: list[tuple[str, ...]], cardinalities: dict[str, int]
) -> PartitionPlan:
    """Pick the finest 'good' plan (max pruning without small files)."""
    plans = [evaluate_plan(total_mb, keys, cardinalities) for keys in candidates]
    good = [p for p in plans if p.verdict == "good"]
    if not good:
        raise ValueError(
            f"no candidate hits the {TARGET_MIN_MB}-{TARGET_MAX_MB} MB window; "
            f"verdicts: {[(p.keys, p.verdict) for p in plans]}"
        )
    return max(good, key=lambda p: p.partition_count)


def pruning_ratio(
    plan: PartitionPlan, filtered_key_cardinality: int, selected_values: int
) -> float:
    """Fraction of data a query must scan when filtering one partition key.

    E.g. partitioned daily (365), query wants 7 days -> scans 7/365 ≈ 2%.
    """
    return round(selected_values / filtered_key_cardinality, 4)
