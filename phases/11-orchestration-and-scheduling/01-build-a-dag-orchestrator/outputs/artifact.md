# Artifact — Orchestration Design Review Checklist

Run this against ANY dag — homegrown, Airflow, Dagster, or a pile of cron jobs
pretending not to be a DAG.

## Graph hygiene
- [ ] Dependencies are declared, not implied by schedule times ("runs an hour later" ≠ a dependency)
- [ ] DAG validates before execution: unknown deps and cycles fail at deploy time
- [ ] Task granularity = smallest unit worth retrying alone
- [ ] No hidden edges: if task B reads what task A writes, there is a declared A→B edge

## Failure semantics
- [ ] Every task has an explicit retry budget (0 is a valid, deliberate answer)
- [ ] Retry delays have backoff/jitter for network-facing tasks
- [ ] A failed task SKIPS its descendants — stale-input runs are impossible
- [ ] Independent branches proceed despite unrelated failures
- [ ] SKIPPED is alerted like FAILED (skipped = silently missing data)

## State & resume
- [ ] State persisted after EVERY task, off the worker's disk in production
- [ ] Resume re-runs only non-successes; verified by a test that counts executions
- [ ] All tasks idempotent (phase 05 checklist) — resume is unsafe otherwise
- [ ] Tasks communicate through storage, never process memory
      (chaos test: delete an intermediate, resume, expect a clean failure — not garbage)

## Time
- [ ] Logical date is a parameter flowing to every task; no task calls today()
- [ ] Schedule (when to trigger) is separate from DAG logic (what to do)
- [ ] Catchup/backfill policy is explicit: which dates, what order, what parallelism

## Operations
- [ ] One command reruns one task, one branch, or one whole date
- [ ] Run history queryable: state, attempts, duration, error per task per date
- [ ] On-call runbook links from every alert to the task's docs
- [ ] The DAG's owner is written down (a team, not a person who might be on holiday)
