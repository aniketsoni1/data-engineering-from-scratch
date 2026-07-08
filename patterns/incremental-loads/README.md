# Pattern — Incremental Loads (high watermark + overlap)

**Problem.** Full reloads grow linearly with history; naive `updated_at > last_run`
extracts silently LOSE rows that commit late with earlier timestamps (a transaction
that started 10:04 and committed 10:09 after your 10:08 run).

**Solution.** Persist a high watermark; extract past `watermark − overlap`; merge
idempotently by key (delete+insert or MERGE), so the deliberately re-read overlap
band overwrites itself; advance the watermark to the max seen.

**Files.** `example.py` (the sync loop), `test_incremental_loads.py` (5 tests incl.
the late-commit save and the no-duplicates proof).

## Production notes
- Overlap size = your source's max commit lag (measure it; 2× the p99 as a start).
  Too small loses data; too large just costs a slightly bigger merge.
- Watermark on the SOURCE's change column (`updated_at`, LSN, kafka offset), never
  wall-clock "now". Deletes need soft-delete flags or CDC — a watermark can't see rows vanish.
- Persist watermarks transactionally WITH the load (same DB/manifest), or a crash
  between merge and watermark-write double-extracts (harmless) / skips (not harmless — order matters: merge first, then advance).
- One watermark per (source table, target); never share across tables.
- Backfills bypass the watermark by design — see `patterns/backfills`.
