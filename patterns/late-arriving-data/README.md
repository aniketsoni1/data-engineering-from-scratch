# Pattern — Late-Arriving Data (partition restatement)

**Problem.** Facts land days after they happened. Appending them double-counts
against published aggregates; dropping them under-reports; full-history
recomputes don't scale.

**Solution.** Route incoming facts (on-time / late / future=refuse), find the
partitions the late facts touch, recompute exactly those from the complete fact
set, overwrite (phase 05 semantics), and stamp `restated_at` so consumers can
tell numbers moved.

**Files.** `example.py`, `test_late_arriving_data.py` (6 tests — including an
HONEST one proving this pattern does not replace dedup for redelivered batches).

## Production notes
- Publish a restatement policy: "daily numbers may move for up to N days"
  (streaming's allowed-lateness — phase 12 — in batch clothing). Finance needs
  to know when a day is FINAL.
- The `restated_at` column is the cheap version of a restatement log; regulated
  environments want the full log (partition, old value, new value, when, why).
- Future-dated facts are refused, not stored: a producer clock bug caught at the
  door costs one batch; stored, it poisons max-timestamp watermarks everywhere.
- Cap the restatement window; facts older than it go to a manual review queue —
  unbounded restatement makes every historical number permanently provisional.
- Pair with `patterns/deduplication` when the late channel can redeliver.
