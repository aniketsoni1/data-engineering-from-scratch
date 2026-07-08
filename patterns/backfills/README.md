# Pattern — Backfills

**Problem.** "Reprocess last quarter" as a for-loop over 90 days with no plan, no
resume, and no throttle: it hammers the source, dies on day 41, and nobody knows
which days are actually done.

**Solution.** A driver with four disciplines: an explicit chunked PLAN (oldest
first — cumulative downstream logic needs causal order), a DRY-RUN that prints
the plan and touches nothing, a resume LEDGER so reruns skip completed days, and
bounded chunks as the throttle.

**Files.** `example.py`, `test_backfills.py` (6 tests incl. the
fail-at-day-6-resume drill).

## Production notes
- Backfills presuppose phase 05: per-day jobs MUST be idempotent, or the resume
  ledger is a lie.
- Announce backfills: downstream freshness alerts (phase 17) will fire as old
  partitions restate; silence them deliberately, not accidentally.
- Throttle for the SOURCE's sake too (API quotas, replica lag), not just the
  warehouse; chunk_days is your rate limiter.
- Oldest-first matters when anything downstream is cumulative (SCD2 versions,
  running totals). Newest-first backfills produce plausible-looking wrong history.
- Big backfills want a separate compute queue/warehouse slot — never let a
  90-day reprocess starve tonight's production run.
