"""Starter core: identifier normalization + union-find identity clustering.

Identity resolution's honest core: normalize identifiers, then treat
"record shares an identifier with record" as edges and take connected
components. Everything fancier (fuzzy names, ML scoring) layers on top —
and needs THIS to be right first.
"""

from __future__ import annotations

import re


def normalize_email(raw: str | None) -> str | None:
    """Lowercase + trim. Deliberately does NOT strip gmail dots — document
    your own policy; this one favors precision over recall."""
    if not raw or "@" not in raw:
        return None
    return raw.strip().lower()


def normalize_phone(raw: str | None) -> str | None:
    """Digits only, last 10 kept (naive NANP-ish); None if too short."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    return digits[-10:] if len(digits) >= 10 else None


class UnionFind:
    """Path-compressed union-find — the clustering engine."""

    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # compress
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)  # deterministic root


def resolve(records: list[dict]) -> dict[str, list[str]]:
    """records: [{record_id, email?, phone?}] → {cluster_root: [record_ids]}.

    Records sharing ANY normalized identifier cluster together, transitively.
    """
    uf = UnionFind()
    by_identifier: dict[str, str] = {}
    for r in records:
        uf.find(r["record_id"])
        for kind, norm in (
            ("email", normalize_email(r.get("email"))),
            ("phone", normalize_phone(r.get("phone"))),
        ):
            if norm is None:
                continue
            key = f"{kind}:{norm}"
            if key in by_identifier:
                uf.union(r["record_id"], by_identifier[key])
            else:
                by_identifier[key] = r["record_id"]

    clusters: dict[str, list[str]] = {}
    for r in records:
        clusters.setdefault(uf.find(r["record_id"]), []).append(r["record_id"])
    return {root: sorted(members) for root, members in clusters.items()}
