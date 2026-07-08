---
title: Environment Bootstrap — the Data Engineer's Doctor Script
phase: 00-setup-and-tooling
lesson: 01-environment-bootstrap
tags: [setup, tooling, duckdb, environments]
tools: [python, duckdb, venv]
estimated_time_minutes: 60
difficulty: beginner
artifact: outputs/artifact.md
---

# Environment Bootstrap — the Data Engineer's Doctor Script

Every data engineering failure story has a boring first chapter: "it worked on my machine."
Before touching pipelines, you will build the tool that kills that chapter — an
**environment doctor**: a script that proves, in one command, that a machine can run this
repo's entire stack. You will keep this habit for every project you ever ship.

## The real-world problem

A teammate clones your pipeline repo on a fresh laptop. Python is 3.9 (too old), `duckdb`
is missing, and the first real error appears 40 minutes into a backfill — as a cryptic
`AttributeError` deep inside a transform. Multiply that by every new hire, every CI runner
image bump, and every "quick fix" on a production box, and environment drift becomes one of
the most expensive non-problems in data engineering. Mature teams make environments
*provable*: a doctor script runs in CI and on laptops, and failing it blocks everything else.

## Concepts

An environment check has three layers, each catching a different failure class:

1. **Interpreter** — the Python version gate. Syntax like `match` or `tomllib` imports fail
   on old interpreters in ways that surface far from the cause.
2. **Dependencies** — importability *and* minimum versions. An importable-but-ancient
   package is the sneakiest failure: APIs drift silently.
3. **Behaviour** — a smoke ETL. Import checks prove packages exist; only running a tiny
   end-to-end job proves the stack actually works (DuckDB can read a CSV, aggregate it,
   and produce exactly the numbers we expect).

The behaviour layer is the one most teams skip and the one that catches real breakage:
a broken libc, a corrupted wheel, a filesystem without write permission.

## Build it

`code/main.py` implements the doctor in three functions, mirroring the three layers:

- `check_python()` compares `sys.version_info` against `MIN_PYTHON = (3, 11)`. The version
  is injectable as an argument — that is what makes the function testable without owning
  seventeen Python installs.
- `check_package(module, minimum)` imports the module, reads `__version__`, and compares
  parsed version tuples. `parse_version` handles the messy reality that `"1.5.4"` and
  `"15.0.0"` must compare numerically, not alphabetically (`"9" > "15"` as strings!).
- `smoke_etl(csv_path)` loads `data/sample/orders_smoke.csv` into DuckDB, aggregates
  revenue per category, and returns sorted results. `run_doctor()` compares them to the
  contract in `data/expected/smoke_summary.csv` — the first *expected-output test* of many
  in this curriculum.

Run it:

```bash
cd phases/00-setup-and-tooling/01-environment-bootstrap/code
python main.py
```

## Use it

A healthy machine prints one `ok` line per check and exits `0`:

```text
ok   python >= 3.11             (found 3.12.3)
ok   duckdb >= 1.0.0            (found 1.5.4)
ok   smoke etl                  (3 categories, totals match expected contract)
environment: HEALTHY
```

Break it on purpose — `pip uninstall pyarrow` — and rerun. The doctor names the missing
piece *before* any pipeline does. Exit code `1` means CI fails fast, which is exactly what
you want: the cheapest place to catch an environment bug is the first second of the build.

Then run the tests, which exercise pass and fail paths without touching your real setup:

```bash
pytest tests/ -v
```

## Production considerations

- **Run the doctor in CI on every workflow.** This repo's `ci.yml` effectively does this:
  installing pinned requirements and running tests is the doctor at scale.
- **Pin floors, not exact versions, in libraries; pin exactly in applications.** Curriculum
  repos and libraries use `>=` floors; a production pipeline image should pin `==` and be
  rebuilt deliberately.
- **Doctor scripts belong in runbooks.** "Run `python main.py`, paste the output" is the
  best first line of any on-call escalation about a broken box.
- **Version parsing is a solved problem at scale** — use `packaging.version` when you can
  afford the dependency; we hand-roll a minimal parser here to see what it must handle.
- **Never auto-fix.** A doctor diagnoses; letting it `pip install` things turns a read-only
  check into a machine-mutating side effect nobody audited.

## The artifact

`outputs/artifact.md` is a reusable **workstation & CI bootstrap checklist** — the exact
sequence to take any machine from zero to trusted, plus the doctor pattern to copy into
future projects.

## Further reading

- DuckDB documentation — https://duckdb.org/docs/
- Python packaging version specifiers — https://packaging.python.org/en/latest/specifications/version-specifiers/
- "Reproducible Environments" chapter of *The Missing README*
