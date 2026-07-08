---
title: Build a DAG Orchestrator
phase: 11-orchestration-and-scheduling
lesson: 01-build-a-dag-orchestrator
tags: [orchestration, dag, retries, state, resume, scheduling]
tools: [python]
estimated_time_minutes: 150
difficulty: advanced
artifact: outputs/artifact.md
---

# Build a DAG Orchestrator

Airflow has ~3,000 contributors; its load-bearing ideas fit in 200 lines. Build those
lines yourself once and every orchestrator you ever touch — Airflow, Dagster, Prefect,
GitHub Actions — becomes a familiar machine with different paint. More importantly,
you'll understand *why* they demand idempotent tasks, and what actually happens when
you click "clear and rerun".

## The real-world problem

Your nightly ELT is a shell script: extract, validate, transform, load, report, one
after another. Transform crashes at 03:12. The script dies; validate's clean bill of
health is lost; the rerun starts from zero and extract hammers the source API again
(the vendor emails). Worse, when transform fails, *nothing* tells load and report they
should not run — one night they ran against yesterday's transform output and published
stale numbers labeled as fresh. Every one of these failure modes has a name and a
mechanism, and together those mechanisms *are* an orchestrator.

## Concepts

- **The DAG** — tasks + dependency edges. Validation happens *before* execution:
  unknown deps and cycles are compile-time errors (phase 09's topo sort, now with
  execution semantics attached).
- **Retry budgets per task** — transient failures get `retries` × `retry_delay` (with
  injected sleep — the phase 04 trick — so tests assert instantly).
- **Failure isolation** — a failed task marks descendants `SKIPPED`; *unrelated
  branches keep running*. Partial progress beats all-or-nothing: cleanup still runs,
  validate's result still counts.
- **State after every task** — the orchestrator persists `{task: state, attempts,
  error}` to JSON after each task completes. A crash leaves a resume point, not a
  mystery.
- **Resume** re-runs only non-successes. This is only sound because of two contracts:
  tasks are **idempotent** (phase 05) and tasks communicate **through storage, not
  memory**. The example DAG writes every intermediate to `workdir/` — and one test
  deletes an upstream file mid-resume to prove the rule is real, not rhetorical.

## Build it

`code/main.py`: `Dag` (decorator registration + validation), `Orchestrator`
(`_execute_with_retries`, skip cascade, `_save_state` after every task, `resume`), and
`build_example_dag` — a diamond-shaped mini-ELT (`extract → {validate, transform} →
load → report`, plus an independent `cleanup`).

```bash
cd phases/11-orchestration-and-scheduling/01-build-a-dag-orchestrator/code
python main.py --fail-transform    # watch the skip cascade
python main.py --resume            # fix deployed: only the tail re-runs
```

## Use it

The test suite is an incident-response drill. `test_failure_skips_descendants_but_not_
siblings` pins the blast radius: transform fails → load and report SKIPPED, while
validate and cleanup SUCCEED. `test_resume_reruns_only_the_failed_and_skipped_tail`
proves the fix-and-resume workflow executes exactly `["transform", "load", "report"]`
— extract is never re-run, the vendor never emails. And
`test_resume_depends_on_storage_not_memory` deletes `extract.json` before resuming to
demonstrate *why* in-memory task communication and resumability cannot coexist.

## Production considerations

- **This is a teaching skeleton** — run real workloads on Airflow/Dagster/Prefect or,
  for repo-sized jobs, GitHub Actions (this repo's `data-pipeline.yml` is orchestration
  with zero servers). What transfers: DAG validation, retry policy, skip semantics,
  state, resume.
- **Schedules are just triggers.** Cron decides *when* `run()` is called; everything
  in this lesson is about *what happens after*. Keep the two concerns separate.
- **Task granularity**: too coarse → reruns are expensive; too fine → scheduling
  overhead dominates. Rule of thumb: a task is the smallest unit you'd want to retry
  *alone*.
- **State belongs off-box** in production (database/object store) — local JSON dies
  with the worker. The schema you'd persist is exactly this lesson's.
- **Alerting on SKIPPED** matters as much as on FAILED: skipped loads are silently
  missing data (phase 17 turns this into SLOs).

## The artifact

`outputs/artifact.md` — the **Orchestration Design Review Checklist**: the questions to
ask of any DAG (yours or a vendor's) before trusting it with a nightly.

## Further reading

- Airflow's docs on idempotency & task design (recognize every rule from this lesson)
- Dagster's "software-defined assets" — the same DAG, declared data-first
