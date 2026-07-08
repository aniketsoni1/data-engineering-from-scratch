"""Starter core: bus factor — the metric maintainers feel in their spine.

Definition used here: the SMALLEST set of contributors whose commits
cover >= the threshold share (default 50%). bus_factor == 1 means one
person's vacation stalls the project.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class BusFactor:
    factor: int
    critical_set: tuple[str, ...]
    coverage: float  # share actually covered by the critical set


def bus_factor(commits_by_author: dict[str, int], threshold: float = 0.5) -> BusFactor:
    """Greedy top-down cover — exact for this monotone problem."""
    if not commits_by_author:
        return BusFactor(0, (), 0.0)
    if not 0 < threshold <= 1:
        raise ValueError("threshold must be in (0, 1]")
    total = sum(commits_by_author.values())
    covered = 0
    critical: list[str] = []
    for author, n in Counter(commits_by_author).most_common():
        critical.append(author)
        covered += n
        if covered / total >= threshold:
            break
    return BusFactor(len(critical), tuple(critical), round(covered / total, 3))


def strip_bots(commits_by_author: dict[str, int]) -> dict[str, int]:
    """Bots pad contributor counts and flatter the bus factor. Strip them."""
    return {a: n for a, n in commits_by_author.items() if not a.endswith("[bot]")}
