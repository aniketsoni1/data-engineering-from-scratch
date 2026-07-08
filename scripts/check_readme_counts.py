#!/usr/bin/env python3
"""Verify the numbers advertised in README.md match reality.

Checks the shields.io badges (``lessons-N``, ``phases-N``) and the counts in
the curriculum summary line against what is actually on disk. Docs that lie
about their own size are the documentation equivalent of a failed data
quality check — so this runs in CI.

Usage:
    python scripts/check_readme_counts.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import REPO_ROOT, iter_lessons, iter_phase_dirs  # noqa: E402


def actual_counts() -> dict[str, int]:
    patterns_dir = REPO_ROOT / "patterns"
    capstones_dir = REPO_ROOT / "capstones"
    return {
        "lessons": len(iter_lessons(with_frontmatter=False)),
        "phases": len(iter_phase_dirs()),
        "patterns": len([p for p in patterns_dir.iterdir() if p.is_dir()])
        if patterns_dir.is_dir()
        else 0,
        "capstones": len([p for p in capstones_dir.iterdir() if p.is_dir()])
        if capstones_dir.is_dir()
        else 0,
    }


def main() -> int:
    readme = REPO_ROOT / "README.md"
    if not readme.is_file():
        print("FAIL: README.md not found", file=sys.stderr)
        return 1
    text = readme.read_text(encoding="utf-8")
    actual = actual_counts()
    failures: list[str] = []

    # --- shields.io badges: badge/lessons-20-... and badge/phases-20-... ----
    for kind in ("lessons", "phases"):
        m = re.search(rf"badge/{kind}-(\d+)-", text)
        if not m:
            failures.append(f"README is missing the {kind} badge")
        elif int(m.group(1)) != actual[kind]:
            failures.append(
                f"README {kind} badge says {m.group(1)}, repo actually has {actual[kind]}"
            )

    # --- prose counts: "N patterns", "N capstones" (first occurrence) -------
    for kind in ("patterns", "capstones"):
        m = re.search(rf"(\d+)\s+(?:reusable\s+|guided\s+)?{kind}", text)
        if m and int(m.group(1)) != actual[kind]:
            failures.append(f"README claims {m.group(1)} {kind}, repo actually has {actual[kind]}")

    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    print(
        "README counts verified: "
        f"{actual['lessons']} lessons, {actual['phases']} phases, "
        f"{actual['patterns']} patterns, {actual['capstones']} capstones"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
