#!/usr/bin/env python3
"""Scaffold a new lesson that satisfies the full lesson contract.

The generated lesson passes ``audit_lessons.py``, ``validate_quiz_schema.py``
and ``pytest`` immediately — contributors replace working placeholders with
real content instead of fighting the contract.

Usage:
    python scripts/create_new_lesson.py \
        --phase 05-batch-pipelines \
        --slug 02-backfill-driver \
        --title "Backfill Driver" \
        --difficulty intermediate \
        --minutes 90 \
        --tags batch,backfill --tools python,duckdb
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import ALLOWED_DIFFICULTY, PHASES_DIR, slug_ok  # noqa: E402

DOC_TEMPLATE = """\
---
title: {title}
phase: {phase}
lesson: {slug}
tags: [{tags}]
tools: [{tools}]
estimated_time_minutes: {minutes}
difficulty: {difficulty}
artifact: outputs/artifact.md
---

# {title}

<!-- TODO: one-paragraph hook — why should a busy engineer care? -->

## The real-world problem

<!-- TODO: describe the concrete production scenario this lesson solves. -->

## Build it

<!-- TODO: walk through building the solution in code/main.py, step by step. -->

```bash
python code/main.py --help
```

## Use it

<!-- TODO: run the solution against data/sample/ and interpret the output. -->

## Production considerations

<!-- TODO: failure modes, scaling, monitoring, cost, security. -->

## Further reading

<!-- TODO: 2-3 high-quality references. -->
"""

MAIN_TEMPLATE = '''\
"""{title} — lesson implementation.

TODO: replace this working placeholder with the real lesson code.
Keep the contract: type hints, docstrings, pathlib, no absolute paths.
"""

from __future__ import annotations

import argparse
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DIR = LESSON_DIR / "data" / "sample"


def transform(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """TODO: the lesson's core transformation (placeholder: passthrough)."""
    return list(rows)


def run(input_path: Path) -> int:
    """Read the sample CSV and return its row count (placeholder logic)."""
    lines = input_path.read_text(encoding="utf-8").strip().splitlines()
    return max(len(lines) - 1, 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE_DIR / "input.csv")
    args = parser.parse_args()
    print(f"rows={{run(args.input)}}")


if __name__ == "__main__":
    main()
'''

TEST_TEMPLATE = '''\
"""Contract-compliant starter tests. Replace with real behavioural tests."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "input.csv"


def test_sample_data_exists():
    assert SAMPLE.is_file()


def test_run_counts_rows():
    assert main.run(SAMPLE) == 3


def test_run_ignores_header():
    assert main.run(SAMPLE) < len(SAMPLE.read_text().splitlines())


def test_transform_is_pure():
    rows = [{"a": "1"}]
    assert main.transform(rows) == rows
    assert main.transform(rows) is not rows


def test_transform_empty():
    assert main.transform([]) == []
'''


def build_quiz(phase: str, slug: str) -> dict:
    return {
        "lesson": f"{phase}/{slug}",
        "questions": [
            {
                "id": f"q{i}",
                "question": f"TODO question {i}?",
                "options": [
                    f"TODO correct answer {i}",
                    f"TODO distractor {i}a",
                    f"TODO distractor {i}b",
                    f"TODO distractor {i}c",
                ],
                "answer_index": 0,
                "explanation": f"TODO explain answer {i}.",
            }
            for i in range(1, 7)
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase", required=True, help="existing phase slug, e.g. 05-batch-pipelines"
    )
    parser.add_argument("--slug", required=True, help="new lesson slug, e.g. 02-backfill-driver")
    parser.add_argument("--title", required=True)
    parser.add_argument("--difficulty", choices=ALLOWED_DIFFICULTY, default="intermediate")
    parser.add_argument("--minutes", type=int, default=90)
    parser.add_argument("--tags", default="todo", help="comma-separated")
    parser.add_argument("--tools", default="python", help="comma-separated")
    args = parser.parse_args()

    phase_dir = PHASES_DIR / args.phase
    if not phase_dir.is_dir():
        print(f"FAIL: phase {args.phase!r} does not exist under phases/", file=sys.stderr)
        return 1
    if not slug_ok(args.slug):
        print(f"FAIL: slug {args.slug!r} must be NN-kebab-case", file=sys.stderr)
        return 1
    lesson_dir = phase_dir / args.slug
    if lesson_dir.exists():
        print(f"FAIL: {lesson_dir} already exists", file=sys.stderr)
        return 1

    fmt = dict(
        title=args.title,
        phase=args.phase,
        slug=args.slug,
        minutes=args.minutes,
        difficulty=args.difficulty,
        tags=", ".join(t.strip() for t in args.tags.split(",")),
        tools=", ".join(t.strip() for t in args.tools.split(",")),
    )

    (lesson_dir / "docs").mkdir(parents=True)
    (lesson_dir / "code" / "tests").mkdir(parents=True)
    (lesson_dir / "data" / "sample").mkdir(parents=True)
    (lesson_dir / "data" / "expected").mkdir(parents=True)
    (lesson_dir / "outputs").mkdir(parents=True)

    (lesson_dir / "docs" / "en.md").write_text(DOC_TEMPLATE.format(**fmt), encoding="utf-8")
    (lesson_dir / "code" / "main.py").write_text(MAIN_TEMPLATE.format(**fmt), encoding="utf-8")
    (lesson_dir / "code" / "tests" / "test_main.py").write_text(TEST_TEMPLATE, encoding="utf-8")
    (lesson_dir / "code" / "README.md").write_text(
        f"# {args.title} — code\n\n"
        "```bash\npython main.py --help\npytest tests/ -v\n```\n\n"
        "TODO: document what main.py does and how to extend it.\n",
        encoding="utf-8",
    )
    (lesson_dir / "data" / "sample" / "input.csv").write_text(
        "id,value\n1,alpha\n2,beta\n3,gamma\n", encoding="utf-8"
    )
    (lesson_dir / "data" / "expected" / "output.csv").write_text(
        "id,value\n1,alpha\n2,beta\n3,gamma\n", encoding="utf-8"
    )
    (lesson_dir / "outputs" / "artifact.md").write_text(
        f"# Artifact — {args.title}\n\nTODO: a reusable checklist, template, or SQL pattern.\n",
        encoding="utf-8",
    )
    (lesson_dir / "quiz.json").write_text(
        json.dumps(build_quiz(args.phase, args.slug), indent=2) + "\n", encoding="utf-8"
    )

    print(f"Scaffolded {lesson_dir}")
    print("Next steps:")
    print(f"  1. Write the lesson:      {lesson_dir}/docs/en.md")
    print(f"  2. Implement + test:      pytest {lesson_dir}/code/tests -v")
    print("  3. Validate:              python scripts/audit_lessons.py")
    print("  4. Rebuild the catalog:   python scripts/build_catalog.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
