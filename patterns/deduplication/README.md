# Pattern — Deduplication (policy-based)

**Problem.** At-least-once delivery, replays, and multi-source merges guarantee
duplicates. `SELECT DISTINCT` keeps an *arbitrary* survivor — a business decision
made by the query planner.

**Solution.** Name the policy and encode it in the window's ORDER BY:
`first_wins` (replays), `latest_wins` (corrections), `most_complete` (source
merges). Always emit a duplicate report — collapse counts are a producer-health
metric.

**Files.** `example.py`, `test_deduplication.py` (6 tests).

## Production notes
- The dedup KEY is as much a decision as the strategy (natural key? composite?).
  Wrong key = merging different entities. Test with known collisions.
- Every ORDER BY ends with a deterministic tiebreaker (here: source_file) —
  untied windows return different survivors run-to-run (phase 07's rule).
- Dedup exactly ONCE per dataset (silver layer), documented next to the SQL.
  Re-dedup downstream means nobody trusts the first one.
- Alert on duplicate-rate spikes: a producer stuck in a retry loop shows up here
  first (wire `duplicate_report` counts into the phase 10 engine).
