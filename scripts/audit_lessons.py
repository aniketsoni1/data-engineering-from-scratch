#!/usr/bin/env python3
"""Audit every lesson against the lesson contract (see AGENTS.md).

Checks, per lesson:
  * directory naming (``NN-kebab-case``)
  * required files: docs/en.md, code/main.py, code/README.md,
    code/tests/test_main.py, quiz.json
  * required dirs with content: data/sample/, data/expected/, outputs/
  * docs frontmatter: all keys present with correct types, difficulty valid,
    ``phase``/``lesson`` match the directory names, artifact path exists
  * required doc sections in order
  * at least 5 test functions
  * at least one Markdown artifact in outputs/
  * no absolute user paths in code
  * no data file larger than 600 KB

Exit code 0 when the curriculum is contract-clean, 1 otherwise.

Usage:
    python scripts/audit_lessons.py [--quiet] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (  # noqa: E402
    ALLOWED_DIFFICULTY,
    REQUIRED_DOC_SECTIONS,
    REQUIRED_FRONTMATTER,
    REQUIRED_LESSON_DIRS,
    REQUIRED_LESSON_FILES,
    Lesson,
    count_test_functions,
    iter_lessons,
    slug_ok,
)

MAX_DATA_FILE_KB = 600
ABS_PATH_RE = re.compile(r"([\"'])(/Users/|/home/|[A-Za-z]:\\\\)")
MIN_TESTS = 5


def audit_lesson(lesson: Lesson) -> list[str]:
    """Return a list of human-readable contract violations for one lesson."""
    errors: list[str] = []
    root = lesson.path

    if not slug_ok(lesson.lesson_slug):
        errors.append(f"lesson dir name {lesson.lesson_slug!r} is not NN-kebab-case")
    if not slug_ok(lesson.phase_slug):
        errors.append(f"phase dir name {lesson.phase_slug!r} is not NN-kebab-case")

    for rel in REQUIRED_LESSON_FILES:
        if not (root / rel).is_file():
            errors.append(f"missing required file: {rel}")
    for rel in REQUIRED_LESSON_DIRS:
        d = root / rel
        if not d.is_dir():
            errors.append(f"missing required directory: {rel}/")
        elif not any(p for p in d.rglob("*") if p.is_file() and p.name != ".gitkeep"):
            errors.append(f"required directory is empty: {rel}/")

    # ---- docs -------------------------------------------------------------
    doc = root / "docs" / "en.md"
    if doc.is_file():
        text = doc.read_text(encoding="utf-8")
        fm = lesson.frontmatter
        if not fm:
            errors.append("docs/en.md has missing or unparseable YAML frontmatter")
        else:
            for key, typ in REQUIRED_FRONTMATTER.items():
                if key not in fm:
                    errors.append(f"frontmatter missing key: {key}")
                elif not isinstance(fm[key], typ):
                    errors.append(
                        f"frontmatter key {key!r} should be {typ}, got {type(fm[key]).__name__}"
                    )
            if fm.get("difficulty") not in ALLOWED_DIFFICULTY:
                errors.append(
                    f"frontmatter difficulty {fm.get('difficulty')!r} not in {ALLOWED_DIFFICULTY}"
                )
            if fm.get("phase") != lesson.phase_slug:
                errors.append(
                    f"frontmatter phase {fm.get('phase')!r} != directory {lesson.phase_slug!r}"
                )
            if fm.get("lesson") != lesson.lesson_slug:
                errors.append(
                    f"frontmatter lesson {fm.get('lesson')!r} != directory {lesson.lesson_slug!r}"
                )
            artifact = fm.get("artifact")
            if isinstance(artifact, str) and not (root / artifact).is_file():
                errors.append(f"frontmatter artifact {artifact!r} does not exist")

        positions = [text.find(h) for h in REQUIRED_DOC_SECTIONS]
        for heading, pos in zip(REQUIRED_DOC_SECTIONS, positions):
            if pos == -1:
                errors.append(f"docs/en.md missing section: {heading!r}")
        found = [p for p in positions if p != -1]
        if found != sorted(found):
            errors.append("docs/en.md sections are out of the contract order")

    # ---- code & tests ------------------------------------------------------
    n_tests = count_test_functions(root / "code" / "tests" / "test_main.py")
    if 0 < n_tests < MIN_TESTS:
        errors.append(f"only {n_tests} test functions; contract requires >= {MIN_TESTS}")

    main_py = root / "code" / "main.py"
    if main_py.is_file():
        src = main_py.read_text(encoding="utf-8")
        if ABS_PATH_RE.search(src):
            errors.append("code/main.py contains an absolute user path")
        if '"""' not in src and "'''" not in src:
            errors.append("code/main.py has no module docstring")

    # ---- artifact -----------------------------------------------------------
    outputs = root / "outputs"
    if outputs.is_dir() and not list(outputs.glob("*.md")):
        errors.append("outputs/ contains no Markdown artifact")

    # ---- data hygiene --------------------------------------------------------
    for f in (root / "data").rglob("*"):
        if f.is_file() and f.stat().st_size > MAX_DATA_FILE_KB * 1024:
            errors.append(f"data file too large (> {MAX_DATA_FILE_KB} KB): {f.name}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="only print failures")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    lessons = iter_lessons()
    if not lessons:
        print("FAIL: no lessons found under phases/", file=sys.stderr)
        return 1

    report: dict[str, list[str]] = {}
    for lesson in lessons:
        errors = audit_lesson(lesson)
        report[lesson.rel] = errors
        if errors:
            for e in errors:
                print(f"FAIL {lesson.rel}: {e}", file=sys.stderr)
        elif not args.quiet and not args.json:
            print(f"ok   {lesson.rel}")

    failed = {k: v for k, v in report.items() if v}
    if args.json:
        print(json.dumps({"lessons": len(lessons), "failed": failed}, indent=2))

    if failed:
        print(
            f"\naudit: {len(failed)}/{len(lessons)} lessons violate the contract", file=sys.stderr
        )
        return 1
    if not args.json:
        print(f"audit: all {len(lessons)} lessons satisfy the lesson contract")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
