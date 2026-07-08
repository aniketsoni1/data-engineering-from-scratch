---
title: Capstone Launchpad
phase: 19-capstone-projects
lesson: 01-capstone-launchpad
tags: [capstones, portfolio, rubric, validation]
tools: [python, yaml]
estimated_time_minutes: 90
difficulty: intermediate
artifact: outputs/artifact.md
---

# Capstone Launchpad

Nineteen phases of skills want a place to compound. The `capstones/` directory holds
five real project scaffolds — this lesson is the launch checklist: how to choose,
how to execute in the order that keeps you honest, and how to know you're *done*
(scored, not felt). Its code is a validator + rubric scorer, because the fitting end
to this curriculum is applying data-engineering discipline to your own projects.

## The real-world problem

Portfolio projects die two deaths. Death one: scope — "I'll build a real-time
lakehouse with ML" becomes an empty repo with a great README. Death two: the demo
that works once on one laptop — no tests, no quality checks, not rerunnable — which
is to say, a project that demonstrates the *absence* of the skills it meant to show.
Hiring managers who read data-engineering portfolios look for exactly four signals:
tests that run in CI, quality checks on the data, rerun safety, and honest docs.
Conveniently, that's the rubric.

## Concepts

- **The five capstones** (each README has the architecture, milestones, and GitHub
  Actions notes): Retail Sales Lakehouse (medallion + SCD2 — phases 05-08),
  Financial Transactions Quality Monitor (rules + anomalies — phase 10), Weather &
  Mobility Correlator (extend the shipped pipeline — phases 04-06), Customer 360
  Data Mart (identity resolution + marts — phases 02, 08, 09), GitHub Activity
  Analytics (public API end-to-end — phases 04, 16).
- **Execution order that keeps you honest**: walking skeleton first (tiniest
  end-to-end path, day one), then quality checks *before* features — every
  capstone README repeats it, because everyone ignores it once.
- **The scaffold contract**: README with Mermaid architecture + expected outputs,
  `src/` with real code, `tests/`. Machine-checked by this lesson's validator —
  the same contracts-beat-conventions move as `scripts/audit_lessons.py`.
- **The rubric**: five dimensions (quality 25, testing 25, idempotency 20, docs 15,
  ops 15), scored 0-4, weighted to a verdict: ≥80 ship it, ≥60 polish, else rework.
  Note what the weights say: *half the grade is quality + testing.* That's the
  curriculum's closing argument.

## Build it

```bash
cd phases/19-capstone-projects/01-capstone-launchpad/code
python main.py            # validates every capstone in capstones/
python main.py --assess ../data/sample/example_assessment.yml
```

## Use it

The integration test validates the five *real* capstones in this repo against the
contract — the curriculum eats its own cooking. The example assessment scores 72.5%
→ "polish", weakest dimension: documentation. That's the tool telling a truth every
engineer needs on a loop: the code is ahead of the docs, and shipping means closing
that gap.

## Production considerations

- **Public repos are production.** Secrets hygiene, license, README that runs from
  a fresh clone — the security workflow in this repo is your template.
- **Real data beats synthetic** where licensing allows (Open-Meteo, GitHub API,
  NYC TLC, Capital Bikeshare are all free) — but commit fixtures so CI never
  depends on someone else's uptime (phase 04's rule).
- **Scope is a feature**: a finished bronze-silver-gold with quality gates
  outsignals an unfinished "real-time ML lakehouse" every single time.
- **Write the postmortem even when nothing broke**: a "what I'd do differently"
  section in a capstone README reads as seniority.

## The artifact

`outputs/artifact.md` — the **Capstone Rubric & Reviewer Sheet**: the full 0-4
descriptors per dimension, the pre-flight checklist, and the reviewer questions.

## Further reading

- The five capstone READMEs in `capstones/` — the actual specs
- `AGENTS.md` — the repo's own contract, the model for your capstone's
