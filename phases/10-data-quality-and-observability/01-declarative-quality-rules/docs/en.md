---
title: Declarative Data Quality Rules
phase: 10-data-quality-and-observability
lesson: 01-declarative-quality-rules
tags: [data-quality, observability, rules-engine, freshness, schema-drift]
tools: [python, duckdb, yaml]
estimated_time_minutes: 150
difficulty: advanced
artifact: outputs/artifact.md
---

# Declarative Data Quality Rules

Every data team eventually says the same sentence: *"how did that garbage get to the
dashboard?"* The answer is always the same too: nothing was checking. This lesson builds
the checker — a declarative rules engine where quality expectations live in YAML,
compile to SQL, and produce reports for humans *and* machines. It is the same engine
that guards this repo's sample pipeline (`pipelines/urban-mobility-weather`).

## The real-world problem

Marketing launches "express" shipping. The orders feed starts carrying a status your
pipeline has never seen. Nothing crashes — that is the insidious part — but a CASE
statement downstream buckets `express` into NULL, the conversion dashboard dips, and
two analysts spend a day bisecting SQL. Meanwhile a *different* producer renames
`ordered_at` to `order_ts`, and that one *does* crash — at the worst possible layer,
with a stack trace instead of a diagnosis. One engine should have caught both on
arrival: the new value as a **warn**, the schema drift as a **critical** block.

## Concepts

- **Rules as data.** Checks live in `rules.yml`, not in code. Adding a rule is a
  one-line diff an analyst can review; the engine never changes.
- **The eight checks that matter**: `not_null`, `unique`, `accepted_values`,
  `row_count_between`, `freshness`, `no_duplicate_rows`, `schema` (drift),
  `referential_integrity`. Field experience: these eight catch the vast majority of
  real incidents. (You built four of them in phase 09 — this generalizes the idea
  beyond models to any dataset.)
- **Severity is policy**: `critical` gates the pipeline (exit code 1 with `--strict`);
  `warn` reports without blocking. The express-status rule in the sample is
  deliberately warn-level and deliberately failing — reports must be readable when
  something is actually in them.
- **Deterministic freshness**: "how old is too old" needs a *now*; the engine takes
  `as_of` as a parameter. Tests inject dates; production passes today. Never bury
  wall-clock reads deep in check logic.
- **Checks must not crash.** When a column vanishes, dependent checks *error* — the
  engine converts errors into failed results. The quality report is most needed
  exactly when the data is most broken.

## Build it

`code/main.py`: one small function per check type (read them — each is one SQL
pattern), `run_rules` (load datasets → dispatch checks → collect `CheckResult`s),
`render_markdown` + `write_reports` (human + machine outputs).

```bash
cd phases/10-data-quality-and-observability/01-declarative-quality-rules/code
python main.py --strict
```

## Use it

The sample run yields `9/10 passed`: the express status trips its warn rule, and the
Markdown report shows exactly the line you would paste into Slack. Then read the
sabotage tests: an orphaned `customer_id` flips referential integrity to a blocking
failure; renaming `ordered_at` triggers the schema-drift check *and* proves the engine
reports (rather than crashes) when the freshness check's column disappears; shifting
`as_of` two months proves freshness. Committed contract:
`data/expected/quality_report.md`.

## Production considerations

- **Wire severity to consequences**: critical failures should stop downstream loads
  (this repo's `data-quality.yml` workflow does exactly that with `--strict`).
- **Rules belong next to the data they guard**, versioned in git, reviewed like code.
  A quality rule nobody can find is a quality rule nobody trusts.
- **Anomaly-based checks** (this week's rows vs trailing average) are the next tier
  beyond static thresholds — add them once static rules are green and boring.
- **Report retention**: keep JSON reports as artifacts (CI uploads them here); trend
  lines of pass-rates are your data platform's health chart.
- **Don't over-rule.** Start with keys, money columns, statuses, freshness. A hundred
  noisy warns train people to ignore the one that matters.

## The artifact

`outputs/artifact.md` — the **Quality Rulebook Starter**: the eight check types with
copy-paste YAML, a severity policy table, and the "which rules first" adoption order.

## Further reading

- This repo's pipeline rules: `pipelines/urban-mobility-weather/config/quality_rules.yml`
- Great Expectations & Soda docs (compare their vocabulary with your 180 lines)
