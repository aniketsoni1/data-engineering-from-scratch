## What & why

<!-- One or two sentences. Link the issue if there is one. -->

## Type of change

- [ ] New lesson
- [ ] Lesson fix / improvement
- [ ] New pattern
- [ ] Scripts / automation
- [ ] Workflows / CI
- [ ] Docs only

## Validation checklist

- [ ] `ruff check .` and `ruff format --check .` pass
- [ ] `pytest` passes locally
- [ ] `python scripts/audit_lessons.py` passes
- [ ] `python scripts/validate_quiz_schema.py` passes (quizzes touched)
- [ ] `python scripts/build_catalog.py --check` passes (catalog in sync)
- [ ] No absolute paths, secrets, keys, or files > 600 KB
- [ ] New code has type hints, docstrings, and tests

## Notes for reviewers

<!-- Anything non-obvious: design decisions, trade-offs, follow-ups. -->
