"""Starter core: trailing-window z-score anomaly detection for batch metrics.

Static rules catch known-bad; anomalies catch never-seen-before. A batch's
volume/amount is scored against the trailing window's mean and stddev.
Warm-up honesty: with < min_history batches, we REPORT insufficient
history instead of pretending a score.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass


@dataclass(frozen=True)
class AnomalyScore:
    metric: str
    value: float
    zscore: float | None  # None during warm-up
    verdict: str  # "ok" | "investigate" | "block" | "warming-up"


def score(
    metric: str,
    value: float,
    history: list[float],
    min_history: int = 5,
    investigate_at: float = 3.0,
    block_at: float = 6.0,
) -> AnomalyScore:
    """Z-score vs trailing history with explicit warm-up and zero-variance handling."""
    if len(history) < min_history:
        return AnomalyScore(metric, value, None, "warming-up")
    mean = statistics.fmean(history)
    stdev = statistics.pstdev(history)
    if stdev == 0:
        z = 0.0 if value == mean else float("inf")
    else:
        z = (value - mean) / stdev
    magnitude = abs(z)
    verdict = (
        "block"
        if magnitude >= block_at
        else ("investigate" if magnitude >= investigate_at else "ok")
    )
    return AnomalyScore(metric, value, round(z, 2) if z != float("inf") else z, verdict)
