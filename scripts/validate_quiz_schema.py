#!/usr/bin/env python3
"""Validate every lesson quiz against the quiz contract.

Schema (stdlib-validated on purpose — no jsonschema dependency):

    {
      "lesson": "<phase-slug>/<lesson-slug>",
      "questions": [                      # exactly 6
        {
          "id": "q1",                     # unique within the quiz
          "question": "...",              # non-empty
          "options": ["a", "b", "c", "d"],# exactly 4, unique, non-empty
          "answer_index": 0,              # int in [0, 3]
          "explanation": "..."            # non-empty — teach, don't just grade
        }
      ]
    }

Usage:
    python scripts/validate_quiz_schema.py [--quiet]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import iter_lessons  # noqa: E402

REQUIRED_QUESTIONS = 6
REQUIRED_OPTIONS = 4


def validate_quiz(data: Any, expected_lesson: str) -> list[str]:
    """Return a list of schema violations for one parsed quiz document."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["quiz root must be a JSON object"]

    if data.get("lesson") != expected_lesson:
        errors.append(f"quiz 'lesson' should be {expected_lesson!r}, got {data.get('lesson')!r}")

    questions = data.get("questions")
    if not isinstance(questions, list):
        return errors + ["'questions' must be a list"]
    if len(questions) != REQUIRED_QUESTIONS:
        errors.append(f"expected exactly {REQUIRED_QUESTIONS} questions, got {len(questions)}")

    seen_ids: set[str] = set()
    for i, q in enumerate(questions):
        where = f"questions[{i}]"
        if not isinstance(q, dict):
            errors.append(f"{where}: must be an object")
            continue
        qid = q.get("id")
        if not isinstance(qid, str) or not qid:
            errors.append(f"{where}: missing non-empty string 'id'")
        elif qid in seen_ids:
            errors.append(f"{where}: duplicate id {qid!r}")
        else:
            seen_ids.add(qid)

        if not isinstance(q.get("question"), str) or not q["question"].strip():
            errors.append(f"{where}: 'question' must be a non-empty string")

        options = q.get("options")
        if not isinstance(options, list) or len(options) != REQUIRED_OPTIONS:
            errors.append(f"{where}: 'options' must be a list of exactly {REQUIRED_OPTIONS}")
        else:
            if any(not isinstance(o, str) or not o.strip() for o in options):
                errors.append(f"{where}: every option must be a non-empty string")
            if len(set(options)) != len(options):
                errors.append(f"{where}: options must be unique")

        idx = q.get("answer_index")
        if not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx < REQUIRED_OPTIONS:
            errors.append(f"{where}: 'answer_index' must be an int in [0, {REQUIRED_OPTIONS - 1}]")

        if not isinstance(q.get("explanation"), str) or not q["explanation"].strip():
            errors.append(f"{where}: 'explanation' must be a non-empty string")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    total, bad = 0, 0
    for lesson in iter_lessons(with_frontmatter=False):
        quiz_path = lesson.path / "quiz.json"
        if not quiz_path.is_file():
            print(f"FAIL {lesson.rel}: quiz.json missing", file=sys.stderr)
            bad += 1
            continue
        total += 1
        try:
            data = json.loads(quiz_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"FAIL {lesson.rel}: quiz.json is not valid JSON ({exc})", file=sys.stderr)
            bad += 1
            continue
        errors = validate_quiz(data, f"{lesson.phase_slug}/{lesson.lesson_slug}")
        if errors:
            bad += 1
            for e in errors:
                print(f"FAIL {lesson.rel}: {e}", file=sys.stderr)
        elif not args.quiet:
            print(f"ok   {lesson.rel}")

    if bad:
        print(f"\nquiz validation: {bad} quiz(zes) invalid", file=sys.stderr)
        return 1
    print(f"quiz validation: all {total} quizzes valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
