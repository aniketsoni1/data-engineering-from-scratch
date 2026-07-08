#!/usr/bin/env python3
"""Build the machine-readable curriculum catalog at ``outputs/index.json``.

The catalog is generated purely from lesson frontmatter — lessons are the
single source of truth; the catalog is a derived artifact. Output is
deterministic (no timestamps, stable ordering) so ``--check`` can diff it
byte-for-byte in CI.

Usage:
    python scripts/build_catalog.py            # write outputs/index.json
    python scripts/build_catalog.py --check    # fail if the file is stale
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import REPO_ROOT, dump_json, iter_lessons, iter_phase_dirs, titleize  # noqa: E402

CATALOG_PATH = REPO_ROOT / "outputs" / "index.json"


def build_catalog() -> dict[str, Any]:
    """Assemble the catalog dict from phase dirs + lesson frontmatter."""
    lessons = iter_lessons()
    by_phase: dict[str, list[dict[str, Any]]] = {}

    for lesson in lessons:
        fm = lesson.frontmatter
        entry = {
            "slug": lesson.lesson_slug,
            "title": fm.get("title", titleize(lesson.lesson_slug)),
            "difficulty": fm.get("difficulty", "unknown"),
            "estimated_time_minutes": fm.get("estimated_time_minutes", 0),
            "tags": sorted(fm.get("tags", [])),
            "tools": sorted(fm.get("tools", [])),
            "artifact": fm.get("artifact", ""),
            "paths": {
                "docs": f"{lesson.rel}/docs/en.md",
                "code": f"{lesson.rel}/code/main.py",
                "tests": f"{lesson.rel}/code/tests/test_main.py",
                "quiz": f"{lesson.rel}/quiz.json",
            },
        }
        by_phase.setdefault(lesson.phase_slug, []).append(entry)

    phases = [
        {
            "slug": phase_dir.name,
            "title": titleize(phase_dir.name),
            "lesson_count": len(by_phase.get(phase_dir.name, [])),
            "lessons": by_phase.get(phase_dir.name, []),
        }
        for phase_dir in iter_phase_dirs()
    ]

    all_tags = sorted({t for les in lessons for t in les.frontmatter.get("tags", [])})
    all_tools = sorted({t for les in lessons for t in les.frontmatter.get("tools", [])})
    total_minutes = sum(les.frontmatter.get("estimated_time_minutes", 0) for les in lessons)

    return {
        "schema_version": 1,
        "repo": "data-engineering-from-scratch",
        "counts": {
            "phases": len(phases),
            "lessons": len(lessons),
            "estimated_total_minutes": total_minutes,
        },
        "tags": all_tags,
        "tools": all_tools,
        "phases": phases,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="verify the committed catalog is fresh"
    )
    args = parser.parse_args()

    rendered = dump_json(build_catalog())

    if args.check:
        if not CATALOG_PATH.is_file():
            print("FAIL: outputs/index.json does not exist — run build_catalog.py", file=sys.stderr)
            return 1
        if CATALOG_PATH.read_text(encoding="utf-8") != rendered:
            print(
                "FAIL: outputs/index.json is stale — run `python scripts/build_catalog.py` "
                "and commit the result",
                file=sys.stderr,
            )
            return 1
        print("catalog: outputs/index.json is up to date")
        return 0

    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(rendered, encoding="utf-8")
    print(f"catalog: wrote {CATALOG_PATH.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
