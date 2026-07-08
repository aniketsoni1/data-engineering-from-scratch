# Contributing

Thanks for helping build the most practical open Data Engineering curriculum on GitHub.
This guide is short on purpose. The machine-enforced rules live in [AGENTS.md](AGENTS.md)
and in `scripts/audit_lessons.py` — if the audit passes, you are 90% of the way there.

## Ways to contribute

1. **Fix or improve an existing lesson** — clarity edits, better tests, sharper artifacts.
2. **Add a new lesson** — pick an unclaimed lesson from [ROADMAP.md](ROADMAP.md), open an
   issue with the `lesson proposal` template first so nobody duplicates work.
3. **Add a pattern** — reusable, tested data engineering patterns under `patterns/`.
4. **Improve automation** — scripts, workflows, and the data-quality framework.
5. **Report bugs** — broken code, failing tests, wrong explanations.

## Development setup

```bash
git clone https://github.com/aniketsoni1/data-engineering-from-scratch.git
cd data-engineering-from-scratch
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pre-commit install               # optional but recommended
```

Verify everything is green before you start:

```bash
make all        # lint + tests + curriculum audit + quiz validation + catalog + counts
```

## Adding a lesson

Never build lesson folders by hand — scaffold them:

```bash
python scripts/create_new_lesson.py \
  --phase 05-batch-pipelines \
  --slug 02-backfill-driver \
  --title "Backfill Driver" \
  --difficulty intermediate \
  --minutes 90
```

The scaffolder creates the full lesson contract (docs, code, tests, data, artifact, quiz)
with TODO markers. Fill them in, then run:

```bash
pytest phases/05-batch-pipelines/02-backfill-driver
python scripts/audit_lessons.py
python scripts/validate_quiz_schema.py
```

## Lesson quality bar

- Docs explain a **real problem** first, tools second.
- Code runs offline on a laptop and on the Ubuntu GitHub Actions runner. No paid services,
  no API keys required (optional live-data flags are fine if there is an offline fallback).
- Minimum **5 meaningful unit tests** — test behaviour, not implementation details.
- Sample input in `data/sample/`, expected output in `data/expected/` — small (< 100 KB).
- The artifact in `outputs/` must be something a working engineer would actually reuse.
- Quiz: exactly 6 questions, valid against `scripts/validate_quiz_schema.py`.

## Pull request checklist

- [ ] `ruff check .` and `ruff format --check .` pass
- [ ] `pytest` passes locally
- [ ] `python scripts/audit_lessons.py` passes
- [ ] `python scripts/validate_quiz_schema.py` passes (if you touched a quiz)
- [ ] `python scripts/build_catalog.py --check` passes (catalog up to date)
- [ ] No absolute paths, no secrets, no datasets over 600 KB
- [ ] PR description says *what* changed and *why*

## Commit style

Short imperative subject lines, scoped when useful:
`lesson(05): add backfill driver`, `scripts: harden quiz validator`, `docs: fix typo in roadmap`.

## Code of conduct

Be excellent to each other. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
