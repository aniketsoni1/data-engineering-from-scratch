# AGENTS.md — Operating Manual for Contributors & AI Agents

This file is the repo's constitution. Automation enforces most of it
(`scripts/audit_lessons.py`, `scripts/validate_quiz_schema.py`, CI workflows);
the rest is enforced in review. If this document and a script disagree, fix one
of them in the same PR — never let them drift.

## 1. Repo philosophy

1. **Problems before tools.** Every lesson opens with a production failure that
   hurts, then builds the fix. Tool tours are rejected in review.
2. **Everything runs.** No pseudo-code, no "left as an exercise" for core paths.
   `pytest` green and `python scripts/run_sample_pipeline.py` working are
   non-negotiable invariants of `main`.
3. **Offline-first.** Fixtures are the tested path; live APIs are optional
   flags with graceful fallback. CI must never depend on third-party uptime.
4. **Contracts beat conventions.** If something matters, a script checks it.
5. **Local-first, cloud-shaped.** Free local tools (DuckDB, Parquet, Python)
   arranged in the same shapes learners will meet in any cloud.

## 2. Hard rules (violations block merge)

- No paid services, API keys, or cloud accounts required by any test or lesson.
- No absolute user paths (`/Users/...`, `/home/...`, `C:\...`) anywhere.
- No data file over 600 KB; no committed secrets (security.yml greps).
- No `datetime.now()`/`date.today()` inside lesson logic — time is an injected
  parameter (tests must be deterministic forever).
- Python 3.11+ compatible; `from __future__ import annotations` in every module.
- Money is DECIMAL/cents, never binary floats.
- All code passes `ruff check` and `ruff format --check`.

## 3. Lesson contract (audited by scripts/audit_lessons.py)

```
phases/<NN>-<phase-slug>/<NN>-<lesson-slug>/
├── docs/en.md          # frontmatter + required sections, in order
├── code/main.py        # runnable, typed, docstringed; module docstring required
├── code/README.md      # how to run + test, 5-15 lines
├── code/tests/test_main.py   # >= 5 meaningful tests
├── data/sample/        # committed inputs (small, adversarial by design)
├── data/expected/      # committed output contracts
├── outputs/artifact.md # a reusable artifact a working engineer would keep
└── quiz.json           # exactly 6 questions (schema below)
```

Frontmatter keys (all required): `title`, `phase`, `lesson`, `tags` (list),
`tools` (list), `estimated_time_minutes` (int), `difficulty`
(beginner|intermediate|advanced), `artifact` (path that exists).

Required doc sections, in order: `## The real-world problem`, `## Build it`,
`## Use it`, `## Production considerations`.

Quiz schema: 6 questions × {id (unique), question, options (exactly 4, unique),
answer_index (0-3), explanation (non-empty)}.

## 4. File naming

- Phases and lessons: `NN-kebab-case`. Numbers are two digits, ordered.
- Tests: `test_*.py`; pattern tests carry the pattern name
  (`test_incremental_loads.py`), lesson tests are always `test_main.py`.
- Test modules load `main.py` via `importlib` with a **unique module name**
  (`lesson_NN_MM_main`) registered in `sys.modules` — never `import main`.
- Generated/scratch output goes to `code/_workdir/` (gitignored).

## 5. Dependency policy

`requirements.txt` is the whole universe: duckdb, pandas, pyarrow, PyYAML,
requests, pytest, ruff. Adding a dependency requires: a justification in the
PR, floor-pinning (`>=`), Ubuntu-runner compatibility, and no credentials.
Optional infra (Redpanda, MinIO) lives in `docker/` and is never imported by
tests.

## 6. Testing policy

- Minimum 5 tests per lesson; every pattern and capstone ships tests.
- Test behaviour, not implementation. At least one test per lesson exercises a
  FAILURE path (bad input, crash mid-write, sabotaged data).
- Expected-output files (`data/expected/`) are golden contracts: regenerated
  only deliberately, with the diff visible in the PR.
- Determinism: seeded randomness, injected clocks/sleeps, ORDER BY with
  tiebreakers. A flaky test is a P1 against this repo.
- The full suite must run in under ~2 minutes on a laptop.

## 7. GitHub Actions standards

- Least privilege: `permissions: contents: read` unless a job provably needs
  more (only docs-build writes, and only on main).
- Actions pinned to major versions (`actions/checkout@v4`); no third-party
  marketplace actions without review of their source.
- Every workflow works in a fresh fork with zero secrets configured.
- Caching via `setup-python`'s pip cache keyed on requirements.txt.
- Comments explain each job's purpose — workflows are curriculum too.

## 8. Documentation standards

- Lesson docs teach a problem, not a table of contents. Aim 120-220 lines.
- Prose sections; bullets only where structure genuinely helps.
- Every "Production considerations" section contains at least one thing that
  will feel like a war story, because it is one.
- Cross-link phases and patterns liberally (`patterns/backfills`, `phase 05`).
- British/American spelling: either, consistently within a file.

## 9. Data quality standards

- The eight canonical checks (not_null, unique, accepted_values,
  row_count_between, freshness, no_duplicate_rows, schema,
  referential_integrity) are implemented in phase 10 and in the sample
  pipeline's engine; new datasets in the pipeline get rules in
  `config/quality_rules.yml` in the same PR.
- Severity is policy: critical gates, warn reports. Any warn firing 3 runs in
  a row is fixed or promoted.
- Check errors must surface as failed results, never crash the engine.

## 10. Pull request validation checklist

- [ ] `make all` green locally (lint, tests, audit, quiz, catalog, counts)
- [ ] New/changed lessons pass `scripts/audit_lessons.py`
- [ ] Catalog regenerated if lessons changed (`scripts/build_catalog.py`)
- [ ] Golden-file changes justified in the PR body
- [ ] No new dependencies without the section-5 justification
- [ ] Workflow changes keep least-privilege permissions
- [ ] For agents: state which sections of this file you verified against

## 11. For AI agents specifically

You are welcome here. Follow the contracts above mechanically; when a contract
is ambiguous, prefer the interpretation that keeps `main` green and
deterministic. Never weaken a test to make it pass. If you generate a lesson,
generate its adversarial fixture data first and its prose last — this repo
believes code that runs is the outline that matters.
