# Pattern — Idempotent Pipelines (the reusable core)

**Problem.** Retries and reruns are a fact of orchestrated life. Jobs that
append-on-rerun or leave partial files turn every infrastructure hiccup into a
data incident (the full story: `phases/05-batch-pipelines`).

**Solution.** Three composable primitives: `atomic_replace` (tmp + os.replace),
`RunLedger` (append-only NDJSON audit), `idempotent_run` (skip when same input
fingerprint AND output exists; otherwise transform → atomic write → ledger).

**Files.** `example.py` (~80 lines to steal wholesale),
`test_idempotent_pipelines.py` (6 tests incl. crash-mid-transform and
deleted-output drills).

## Production notes
- The skip check needs BOTH fingerprint match and output existence — the ledger
  records history, the filesystem is current state (test #3 pins this).
- `os.replace` is same-filesystem atomic: tmp file lives NEXT TO the target.
  On object stores use the manifest-commit pattern instead (phase 13).
- Ledgers double as lineage and as SLO raw material (phase 17 consumes exactly
  this shape). Ship them off-box in production.
- `force=True` is an operator tool; log WHO forced (add a `reason` field) —
  every force is a story worth keeping.
