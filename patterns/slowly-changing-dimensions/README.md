# Pattern — Slowly Changing Dimensions (Type 2)

**Problem.** SCD1 (overwrite, phase 08) destroys history: "what tier was this
customer on when they bought?" becomes unanswerable, and past revenue silently
reclassifies whenever an attribute changes.

**Solution.** Version rows with validity intervals: expire the current version
(`valid_to = batch_date, is_current = false`), insert the new one open-ended.
Facts resolve the surrogate key of the version valid **at event time**.

**Files.** `example.py` (expire+insert apply, as-of lookup), `test_scd2.py`
(5 tests incl. the as-of proof and a no-overlapping-intervals invariant).

## Production notes
- The two-step here (expire, then re-stage to insert) is what a single `MERGE`
  statement does in engines that support multi-action merges — same semantics.
- Track only attributes whose history MATTERS; SCD2 on a `last_seen_at` column
  version-explodes the table. Split hot/cold attributes into separate dims if needed.
- `valid_to` convention: exclusive end + `9999-12-31` open sentinel. Pick one
  convention repo-wide; as-of queries break subtly across mixed conventions.
- The no-overlap invariant (last test) belongs in your quality rules — intervals
  drift when someone hand-edits a dimension.
- Late-arriving facts older than the first version need a policy: earliest version,
  UNKNOWN member, or reject queue. Decide before it happens.
